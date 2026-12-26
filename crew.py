import os
from datetime import date
from typing import Callable

from crewai import LLM, Agent, Crew, Task
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

DEFAULT_MODEL = "gemini/gemini-3.5-flash-lite"


class TripRequest(BaseModel):
    city: str = Field(min_length=2, max_length=100)
    travelers: int = Field(ge=1, le=20)
    days: int = Field(ge=1, le=14)
    start_date: date
    budget: str = Field(max_length=20)
    currency: str = Field(default="INR", min_length=3, max_length=5)
    interests: str = Field(default="", max_length=300)
    requirements: str = Field(default="", max_length=500)


class StayOption(BaseModel):
    name: str
    area: str
    estimated_cost_per_night: str
    why_it_fits: str
    link: str = ""


class DayPlan(BaseModel):
    day_number: int
    title: str
    morning: str
    afternoon: str
    evening: str
    routes_and_tips: str
    estimated_cost: str


class BudgetItem(BaseModel):
    category: str
    estimated_cost: str
    notes: str = ""


class MapLocation(BaseModel):
    name: str
    kind: str = "attraction"  # "stay" or "attraction"
    day_number: int | None = None
    area: str = ""
    description: str = ""
    estimated_cost: str = ""
    latitude: float
    longitude: float


class TripPlan(BaseModel):
    title: str
    currency: str
    overview: list[str]
    stays: list[StayOption]
    days: list[DayPlan]
    budget_items: list[BudgetItem]
    total_estimated_cost: str
    tips: list[str]
    locations: list[MapLocation] = Field(default_factory=list)

    def to_markdown(self) -> str:
        lines = [f"# {self.title}", "", "## Trip Overview"]
        lines.extend(f"- {item}" for item in self.overview)

        lines.extend([
            "",
            "## Where to Stay",
            f"| Stay | Area | Est. Cost/Night ({self.currency}) | Why It Fits |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for stay in self.stays:
            name = f"[{stay.name}]({stay.link})" if stay.link else stay.name
            lines.append(
                f"| {name} | {stay.area} | {stay.estimated_cost_per_night} | {stay.why_it_fits} |"
            )

        lines.extend(["", "## Day-by-Day Itinerary"])
        for day in self.days:
            lines.extend([
                "",
                f"### Day {day.day_number}: {day.title}",
                f"- **Morning:** {day.morning}",
                f"- **Afternoon:** {day.afternoon}",
                f"- **Evening:** {day.evening}",
                f"- **Routes & Tips:** {day.routes_and_tips}",
                f"- **Estimated Cost:** {day.estimated_cost}",
            ])

        lines.extend([
            "",
            "## Budget Summary",
            f"| Category | Estimated Cost ({self.currency}) | Notes |",
            "| :--- | :--- | :--- |",
        ])
        for item in self.budget_items:
            lines.append(f"| {item.category} | {item.estimated_cost} | {item.notes} |")
        lines.append(f"| **Total** | **{self.total_estimated_cost}** | Estimated total |")

        lines.extend(["", "## Practical Tips"])
        lines.extend(f"- {tip}" for tip in self.tips)

        return "\n".join(lines)


def get_model_name() -> str:
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def get_search_tools() -> list:
    if os.getenv("SERPER_API_KEY"):
        from crewai_tools import SerperDevTool
        return [SerperDevTool()]
    if os.getenv("TAVILY_API_KEY"):
        from crewai_tools import TavilySearchTool
        return [TavilySearchTool()]
    return []


ProgressCallback = Callable[[dict], None]


def run_trip_crew(
    trip: TripRequest,
    on_progress: ProgressCallback | None = None,
) -> TripPlan:
    llm = LLM(model=get_model_name())
    search_tools = get_search_tools()

    def emit(stage: str, message: str, step: int) -> None:
        if on_progress is not None:
            on_progress({
                "stage": stage,
                "message": message,
                "step": step,
                "total_steps": 3,
            })

    researcher = Agent(
        role="Trip researcher",
        goal="Find real, up-to-date places to stay and visit with prices and links.",
        backstory="An experienced travel researcher.",
        llm=llm,
        tools=search_tools,
        max_iter=3,
        verbose=False,
    )
    optimizer = Agent(
        role="Trip optimizer",
        goal="Plan efficient, budget-friendly routes and costs.",
        backstory="An experienced itinerary planner.",
        llm=llm,
        max_iter=2,
        verbose=False,
    )
    writer = Agent(
        role="Trip writer",
        goal="Produce a clear, structured trip guide matching the requested schema.",
        backstory="An experienced travel writer.",
        llm=llm,
        max_iter=2,
        verbose=False,
    )

    brief = (
        "City: {city}. Travelers: {travelers}. Days: {days}. Start: {start_date}. "
        "Budget: {budget}. Currency: {currency}. Interests: {interests}. Requirements: {requirements}."
    )
    research = Task(
        description=(
            "Suggest places to stay and visit. If a web search tool is available, use it "
            "to verify current prices, opening hours, and real links. " + brief
        ),
        expected_output=(
            "A concise list of stays and attractions with approximate {currency} costs and links when available."
        ),
        agent=researcher,
    )
    itinerary = Task(
        description="Make a day-wise plan with routes and costs in {currency}. " + brief,
        expected_output="A day-wise plan with transport routes and {currency} cost estimates.",
        agent=optimizer,
        context=[research],
    )
    guide = Task(
        description=(
            "Produce the final structured trip plan using the research and itinerary. "
            "Use {currency} for all costs, include one DayPlan per day starting at day_number=1, "
            "include stay links if verified by research, and compute a realistic total_estimated_cost. "
            "Also populate `locations` with accurate approximate `latitude` and `longitude` coordinates "
            "for each recommended stay (kind='stay') and key attraction (kind='attraction', with `day_number`), "
            "including area, short description, and estimated_cost so they can be plotted on an interactive map. "
            + brief
        ),
        expected_output="A structured TripPlan object with overview, stays, day-by-day plans, budget items, tips, and map locations.",
        agent=writer,
        context=[research, itinerary],
        output_pydantic=TripPlan,
    )

    stage_by_agent = {
        "Trip researcher": ("optimizer", "Optimizing routes and budget", 2),
        "Trip optimizer": ("writer", "Writing your structured trip guide", 3),
        "Trip writer": ("done", "Finalizing your trip guide", 3),
    }

    def handle_task_complete(task_output) -> None:
        agent_role = getattr(task_output, "agent", "") or ""
        next_stage = stage_by_agent.get(agent_role)
        if next_stage:
            emit(*next_stage)

    emit("researcher", "Researching places to stay and visit", 1)

    crew = Crew(
        agents=[researcher, optimizer, writer],
        tasks=[research, itinerary, guide],
        task_callback=handle_task_complete,
    )
    result = crew.kickoff(inputs=trip.model_dump(mode="json"))

    if result.pydantic is None:
        raise ValueError("Crew finished without returning a structured TripPlan.")
    return result.pydantic
