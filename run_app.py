import time
import json
import pandas as pd
from datetime import date, timedelta
from clustering import generate_itinerary_task

# Load datasets for transport options
try:
    bus = pd.read_excel('Bus_Timings_dataset.xlsx')
    flight = pd.read_excel('flight_data.xlsx')
    train = pd.read_excel('Train_Timings_dataset.xlsx')
except Exception as e:
    print(f"Warning: Could not load transport datasets: {e}")
    bus = flight = train = pd.DataFrame()

def get_user_input():
    print("\n=== 🌍 Travel Planner CLI Application ===")
    print("Enter your trip details below.\n")
    
    source = input("Enter Source City (e.g., Delhi): ").strip() or "Delhi"
    destination = input("Enter Destination City (e.g., Udaipur): ").strip() or "Udaipur"
    
    while True:
        days_str = input("Enter Number of Days (default: 3): ").strip() or "3"
        try:
            num_days = int(days_str)
            break
        except ValueError:
            print("Please enter a valid number.")

    print("\nEnter Preferences (comma separated, e.g., 'history, lakes, food'):")
    pref_input = input("> ").strip()
    preferences = [p.strip() for p in pref_input.split(",")] if pref_input else []
    
    print("\nEnter Budget Type (Basic, Economy, Standard, Premium, Luxury) [default: Standard]:")
    budget_type = input("> ").strip() or "Standard"
    
    return source, destination, num_days, preferences, budget_type

def show_transport_options(src, dest, ppl=1):
    print(f"\n--- 🚌 Checking Transport from {src} to {dest} ---")
    
    # Simple filter for demonstration (ignoring dates for now as it's a CLI test)
    def filter_transport(df, s_col, d_col):
        if df.empty: return pd.DataFrame()
        return df[(df[s_col].str.lower() == src.lower()) & (df[d_col].str.lower() == dest.lower())]

    buses = filter_transport(bus, 'source_city', 'destination_city')
    trains = filter_transport(train, 'source_city', 'destination_city')
    flights = filter_transport(flight, 'source_city', 'destination_city')

    if not buses.empty:
        print(f"Found {len(buses)} Bus options. Cheapest: ₹{buses['price'].min()}")
    if not trains.empty:
        print(f"Found {len(trains)} Train options. Cheapest: ₹{trains['price'].min()}")
    if not flights.empty:
        print(f"Found {len(flights)} Flight options. Cheapest: ₹{flights['price'].min()}")
    
    if buses.empty and trains.empty and flights.empty:
        print("No direct transport found in datasets for these cities.")

def main():
    # 1. Get Input
    source, destination, num_days, preferences, budget_type = get_user_input()
    
    # 2. Show Transport (Optional but requested "source and destination")
    show_transport_options(source, destination)
    
    print(f"\n[1/3] Sending task to Celery for {destination} ({num_days} days)...")
    
    try:
        # 3. Dispatch Task to Celery
        # Note: generate_itinerary_task only needs destination for POIs
        task = generate_itinerary_task.delay(
            city=destination, 
            num_days=num_days, 
            mandatory_places=[], 
            preferences=preferences, 
            dislikes=[], 
            budget_type=budget_type
        )
        
        # Save Task ID
        with open("last_task_id.txt", "w") as f:
            f.write(task.id)

        print(f"[2/3] Task dispatched! ID: {task.id}")
        print("[3/3] Generating your POIs and Itinerary...")
        
        # 4. Poll for Result
        start_time = time.time()
        while True:
            if task.ready():
                if task.successful():
                    result = task.result
                    elapsed = time.time() - start_time
                    print(f"\n✅ ITINERARY GENERATED! (Took {elapsed:.2f}s)")
                    print("="*60)
                    # Display POIs nicely
                    if 'itinerary' in result:
                        for day, details in result['itinerary'].items():
                            print(f"\n📅 {day.upper()}")
                            for spot in details.get('schedule', []):
                                print(f"  - {spot.get('time', '')}: {spot.get('place', '')} ({spot.get('category', '')})")
                    else:
                        print(json.dumps(result, indent=4, default=str))
                    print("="*60)
                else:
                    print(f"\n❌ TASK FAILED: {task.result}")
                break
            else:
                print(".", end="", flush=True)
                time.sleep(1)
                
    except Exception as e:
        print(f"\nError: {e}")

if __name__ == "__main__":
    main()
