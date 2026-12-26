from datetime import date

from crew import TripRequest, run_trip_crew


def main() -> None:
    trip = TripRequest(
        city="Mumbai, India",
        travelers=4,
        days=2,
        start_date=date(2027, 3, 15),
        budget="Moderate",
        currency="INR",
        interests="Street food, historical landmarks, coastal views",
        requirements="Vehicle for 4 people plus luggage; stay near South Mumbai.",
    )

    def print_progress(event: dict) -> None:
        print(f"[{event['step']}/{event['total_steps']}] {event['message']}...")

    plan = run_trip_crew(trip, on_progress=print_progress)
    print("\n" + plan.to_markdown())


if __name__ == "__main__":
    main()
