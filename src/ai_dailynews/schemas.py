from pydantic import BaseModel, Field
from typing import Literal


class Story(BaseModel):
    item_ids: list[int] = Field(description="IDs of the archive items about this event (the id attribute of each <item>), most relevant first.")
    title: str = Field(description="Neutral, informative title of the story, written in French, 15 words maximum.")
    section: str = Field(description="Section of the story, one of: Politique, Économie, Société, Science & Tech, Environnement, Culture, Sport...")
    summary: str = Field(description="2 to 3 factual sentences in French, drawn only from the RSS items provided. Mention it if the items contradict each other.")
    reason: str = Field(description="One sentence in French explaining why this story deserves its place in the selection (impact, novelty, reach).")
    queries: list[str] = Field(description="2 or 3 web search queries to find more facts on the story, each targeting a different angle (what happened, background, reactions). Every query must contain at least one proper name from the story (person, place, institution, company, date). Never ask for analysis, interpretation or legal qualification. 4 to 10 words, no operators or quotation marks, in French for a French story and in English for an international one.")


class SelectedStories(BaseModel):
    selected_stories: list[Story] = Field(description="The 3 most important stories of the last 24 hours, from most to least important, one entry per event (items about the same event are merged).")


class AdditionalInformation(BaseModel):
    key_facts: list[str] = Field(description="New facts not already in the <rss_items>, one short sentence in French each, ending with the URL of the page that states this fact, in parentheses. Copy figures exactly as that page gives them, and name who gives them (police, ministry, NGO...). Empty list if nothing new was found.")
    context: str = Field(description="2 to 4 sentences in French of background (causes, previous steps, legal or economic context), drawn only from the sources. No URLs. Empty string if none.")    
    disagreements: str = Field(description="Points where sources contradict each other (figures, causes, responsibilities), each version with its source URL, in French. Empty string if none.")
    sources: list[str] = Field(description="URLs of the pages actually used, one per item, copied exactly from the <source> blocks. Empty list if none.")
    status: Literal["complete", "partial", "failed"] = Field(description="'complete' if the note adds enough new facts for the writer to cover the story; 'partial' only if an important angle the queries targeted found nothing; 'failed' if nothing new was found.")
    status_note: str = Field(description="One sentence in French explaining what is missing, or an empty string if status is 'complete'.")


class StoryReport(BaseModel):
    key_takeaway: str = Field(description="Two sentences in French for the top of the email: the key fact, then why it matters.")
    facts: str = Field(description="What happened in the last 24 hours, in detail, in French. Paragraphs separated by a blank line. No URLs.")
    context: str = Field(description="Background in French: causes, previous steps, framework, actors. Paragraphs separated by a blank line. No URLs. Empty string if the material gives none.")
    reactions: str = Field(description="Reactions of the parties involved and next steps as they announce them, in French. No URLs. Empty string if the material gives none.")
    disagreements: str = Field(description="Points where sources contradict each other, each version with who states it, in French. No URLs. Empty string if none.")
    stakes: str = Field(description="What is at stake, every assessment attributed to an actor or a source, in French. No URLs. Empty string if the material does not support it.")
    upcoming: list[str] = Field(description="Upcoming dates and next steps announced in the material, one short item in French each, starting with the date when known. Empty list if none.")
    sources: list[str] = Field(description="URLs from the <research> sources that you actually used, copied exactly. Empty list if none. Never invent or alter a URL.")

