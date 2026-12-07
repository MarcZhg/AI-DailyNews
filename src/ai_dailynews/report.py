import asyncio
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from dataclasses import dataclass
from agents import Agent, Runner, ModelSettings
from ai_dailynews.config import MODEL_NAME, MAX_CONCURRENT_SEARCHES
from ai_dailynews.collect import collect_and_archive
from ai_dailynews.schemas import SelectedStories, AdditionalInformation, StoryReport, Story
from ai_dailynews.prompts.chief_editor import chief_editor_instructions
from ai_dailynews.prompts.investigator import investigator_instructions
from ai_dailynews.prompts.story_writer import story_writer_instructions
from ai_dailynews.prompts.report_delivery import report_delivery_instructions
from ai_dailynews.tools.search import search_tool
from ai_dailynews.tools.mailer import send_email_tool


MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MAX_ITEMS_PER_STORY = 6

search_semaphore = asyncio.Semaphore(MAX_CONCURRENT_SEARCHES)


@dataclass
class Brief:
    rank: int
    story: Story
    items: list[dict]


def today_fr():
    today = datetime.now(ZoneInfo("Europe/Paris")).date()
    return f"{today.day} {MONTHS[today.month - 1]} {today.year}"


def render_archive(items):
    return "\n\n".join(
        f'<item id="{i}">\nTitle: {a["title"]}\nDate: {a["published"]}\n\n{a["summary"]}\n</item>'
        for i, a in enumerate(items)
    )


def render_rss(items):
    return "\n\n".join(
        f'<item>\nTitle: {a["title"]}\nDate: {a["published"]}\nURL: {a["link"]}\n\n{a["summary"]}\n</item>'
        for a in items
    )


def render_story(brief, with_reason=True):
    s = brief.story
    reason = f"Reason: {s.reason}\n" if with_reason else ""
    return (f"<story>\nTitle: {s.title}\nSection: {s.section}\n"
            f"Summary: {s.summary}\nReason: {reason}\n</story>\n\n"
            f"<rss_items>\n{render_rss(brief.items)}\n</rss_items>")


def render_list(values):
    return "\n".join(f"- {v}" for v in values)


def render_note(note):
    if note is None:
        return ""
    return (f"<status>{note.status}</status>\n"
            f"<status_note>{note.status_note}</status_note>\n"
            f"<key_facts>\n{render_list(note.key_facts)}\n</key_facts>\n"
            f"<context>\n{note.context}\n</context>\n"
            f"<disagreements>\n{note.disagreements}\n</disagreements>\n"
            f"<sources>\n{render_list(note.sources)}\n</sources>")


def build_briefs(selection, items):
    briefs = []
    for story in selection.selected_stories:
        ids = [i for i in dict.fromkeys(story.item_ids) if 0 <= i < len(items)]
        picked = [items[i] for i in ids][:MAX_ITEMS_PER_STORY]
        if picked:
            briefs.append(Brief(rank=len(briefs) + 1, story=story, items=picked))
        else:
            print(f"Story discarded (no valid item id): {story.title}")
    return briefs


async def select_stories():
    archives = collect_and_archive()
    if not archives:
        raise RuntimeError("Empty Archive")
    items = list(archives.values())
    input = f"<date>\n{today_fr()}\n</date>\n\n<archives>\n{render_archive(items)}\n</archives>"
    agent = Agent(name="Chief Editor Agent", instructions=chief_editor_instructions, model=MODEL_NAME, output_type=SelectedStories)
    result = await Runner.run(agent, input)
    return build_briefs(result.final_output, items)


async def run_all_searches(briefs):
    results = await asyncio.gather(*(run_searches(brief) for brief in briefs), return_exceptions=True)
    return results


async def run_searches(brief):
    async with search_semaphore:
        agent = Agent(name="Investigation Agent", instructions=investigator_instructions, tools=[search_tool], output_type=AdditionalInformation, model=MODEL_NAME)
        input = f"{render_story(brief)}\n\n<queries>\n{render_list(brief.story.queries)}\n</queries>"
        result = await Runner.run(agent, input)
        return result.final_output


async def write_all_stories(briefs, notes):
    notes = [None if isinstance(n, Exception) else n for n in notes]
    return await asyncio.gather(*(write_story(brief, note) for brief, note in zip(briefs, notes)), return_exceptions=True)


async def write_story(brief, note):
    agent = Agent(name="Story Writer Agent", instructions=story_writer_instructions, model=MODEL_NAME, output_type=StoryReport)
    input = f"{render_story(brief, with_reason=False)}\n\n<research>\n{render_note(note)}\n</research>"
    result = await Runner.run(agent, input)
    return result.final_output


def assemble(brief, report):
    rss_links = [a["link"] for a in brief.items]
    data = {"rank": brief.rank, "section": brief.story.section, "title": brief.story.title, **report.model_dump()}
    data["sources"] = list(dict.fromkeys(rss_links + report.sources))
    return data


async def final_report(finished):
    agent = Agent(name="Report Delivery Agent", instructions=report_delivery_instructions, model=MODEL_NAME, tools=[send_email_tool],
                  model_settings=ModelSettings(tool_choice="required"))
    blocks = "\n\n".join(f"<report>\n{json.dumps(assemble(brief, report), ensure_ascii=False)}\n</report>" for brief, report in finished)
    input = f"<date>\n{today_fr()}\n</date>\n\n<reports>\n{blocks}\n</reports>"
    result = await Runner.run(agent, input)
    return result.final_output


async def run():
    print("Stories selection")
    briefs = await select_stories()
    if not briefs:
        print("No stories selected")
        return
    for brief in briefs:
        print(f"{brief.rank}. {brief.story.title} | items : {len(brief.items)} | requests : {brief.story.queries}")

    print("\nSearching the Web...")
    notes = await run_all_searches(briefs)
    for brief, note in zip(briefs, notes):
        if isinstance(note, Exception):
            print(f"Story {brief.rank} : FAILURE {note!r}")
        else:
            print(f"\n--- Story {brief.rank} ({note.status}) ---")
            print(note.model_dump_json(indent=2))

    print("\nRédaction des rapports...")
    written = await write_all_stories(briefs, notes)
    finished = []
    for brief, w in zip(briefs, written):
        if isinstance(w, Exception):
            print(f"Sujet {brief.rank} : ÉCHEC {w!r}")
        else:
            finished.append((brief, w))
            print(f"Sujet {brief.rank} rédigé")
    if not finished:
        print("Aucun rapport rédigé, pas d'envoi.")
        return

    print("\nMise en forme et envoi...")
    print(await final_report(finished))


def main():
    asyncio.run(run())


if __name__ == "__main__":
    main()