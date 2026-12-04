import asyncio
from datetime import date
from agents import Agent, Runner, ModelSettings
from ai_dailynews.config import MODEL_NAME, MAX_CONCURRENT_SEARCHES
from ai_dailynews.collect import collect_and_archive
from ai_dailynews.schemas import SelectedStories, AdditionalInformation, StoryReport
from ai_dailynews.prompts.chief_editor import chief_editor_instructions
from ai_dailynews.prompts.investigator import investigator_instructions
from ai_dailynews.prompts.story_writer import story_writer_instructions
from ai_dailynews.prompts.report_delivery import report_delivery_instructions
from ai_dailynews.tools.search import search_tool
from ai_dailynews.tools.mailer import send_email_tool


MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


search_semaphore = asyncio.Semaphore(MAX_CONCURRENT_SEARCHES)


async def select_stories():
    archives = collect_and_archive()
    if not archives:
        raise RuntimeError("Empty Archive")
    input_ls = [f"Title: {a["title"]}\n\n{a["summary"]}\n\n Source: {a["link"]}" for a in archives.values()]
    input = "\n\n".join(input_ls)
    agent = Agent(name="Chief Editor Agent", instructions=chief_editor_instructions, model=MODEL_NAME, output_type=SelectedStories)
    result = await Runner.run(agent, input)
    return result.final_output


async def run_all_searches(selection):
    searches = [run_searches(story) for story in selection.selected_stories if story.queries]
    results = await asyncio.gather(*searches, return_exceptions=True)
    return results


async def run_searches(story):
    async with search_semaphore:
        agent = Agent(name="Investigation Agent", instructions=investigator_instructions, tools=[search_tool], output_type=AdditionalInformation, model=MODEL_NAME)
        input = f"<story>\n{story.model_dump_json(indent=4)}\n</story>"
        result = await Runner.run(agent, input)
        return result.final_output


async def write_all_stories(selection, notes):
    notes_by_rank = {note.rank: note for note in notes if not isinstance(note, Exception)}
    all_reports = [write_story(story, notes_by_rank.get(story.rank)) for story in selection.selected_stories]
    results = await asyncio.gather(*all_reports, return_exceptions=True)
    return results


async def write_story(story, note):
    agent = Agent(name="Story Writer Agent", instructions=story_writer_instructions, model=MODEL_NAME, output_type=StoryReport)
    research = note.model_dump_json(indent=4) if note else ""
    input = f"<story>\n{story.model_dump_json(indent=4)}\n</story>\n\n<research>\n{research}\n</research>"
    result = await Runner.run(agent, input)
    return result.final_output


async def final_report(reports):
    agent = Agent(name="Report Delivery Agent", instructions=report_delivery_instructions, model=MODEL_NAME, tools=[send_email_tool],
                  model_settings=ModelSettings(tool_choice="required"))
    today = date.today()
    today_fr = f"{today.day} {MONTHS[today.month - 1]} {today.year}"
    blocks = "\n\n".join(f"<report>\n{r.model_dump_json(indent=4)}\n</report>" for r in sorted(reports, key=lambda r: r.rank))
    input = f"<date>\n{today_fr}\n</date>\n\n<reports>\n{blocks}\n</reports>"
    result = await Runner.run(agent, input)
    return result.final_output


async def run():
    print("Sélection des sujets...")
    selection = await select_stories()
    for s in selection.selected_stories:
        print(f"{s.rank}. {s.title} | requêtes : {s.queries}")

    print("\nRecherches web...")
    results = await run_all_searches(selection)
    for r in results:
        if isinstance(r, Exception):
            print(f"ÉCHEC : {r!r}")
        else:
            print(f"\n--- Sujet {r.rank} ({r.status}) ---")
            print(r.model_dump_json(indent=2))

    print("\nRédaction des rapports...")
    written = await write_all_stories(selection, results)
    reports = []
    for w in written:
        if isinstance(w, Exception):
            print(f"ÉCHEC : {w!r}")
        else:
            reports.append(w)
            print(f"Sujet {w.rank} rédigé")
    if not reports:
        print("Aucun rapport rédigé, pas d'envoi.")
        return

    print("\nMise en forme et envoi...")
    print(await final_report(reports))


def main():
    asyncio.run(run())


if __name__ == "__main__":
    main()