import time
import json
from clustering import generate_itinerary_task

def get_user_input():
    print("\n=== Travel Planner Prototype Tester ===")
    print("Enter the details below to generate a trip itinerary.\n")
    
    city = input("Enter City (default: Wayanad): ").strip() or "Wayanad"
    
    while True:
        days_str = input("Enter Number of Days (default: 3): ").strip() or "3"
        try:
            num_days = int(days_str)
            break
        except ValueError:
            print("Please enter a valid number.")

    print("\nEnter Mandatory Places (comma separated, e.g., 'City Palace, Lake Pichola'):")
    mandatory_input = input("> ").strip()
    mandatory_places = [p.strip() for p in mandatory_input.split(",")] if mandatory_input else []
    
    print("\nEnter Preferences (comma separated, e.g., 'history, lakes, food'):")
    pref_input = input("> ").strip()
    preferences = [p.strip() for p in pref_input.split(",")] if pref_input else []
    
    print("\nEnter Dislikes (comma separated, e.g., 'shopping, hiking'):")
    dislike_input = input("> ").strip()
    dislikes = [p.strip() for p in dislike_input.split(",")] if dislike_input else []

    print("\nEnter Budget Type (Basic, Economy, Standard, Premium, Luxury) [default: Standard]:")
    budget_type = input("> ").strip() or "Standard"
    
    return city, num_days, mandatory_places, preferences, dislikes, budget_type

def main():
    # 1. Get Input
    city, num_days, mandatory_places, preferences, dislikes, budget_type = get_user_input()
    
    print(f"\n[1/3] Sending task to Celery for {city} ({num_days} days) with {budget_type} budget...")
    
    try:
        # 2. Dispatch Task to Redis/Celery
        # .delay() is the method that sends the task to the background worker
        task = generate_itinerary_task.delay(city, num_days, mandatory_places, preferences, dislikes, budget_type)
        
        # Save Task ID for easy retrieval later
        with open("last_task_id.txt", "w") as f:
            f.write(task.id)

        print(f"[2/3] Task dispatched! ID: {task.id}")
        print("(Task ID saved to 'last_task_id.txt' for later retrieval)")
        print("[3/3] Waiting for result from Worker (Ctrl+C to cancel)...")
        
        # 3. Poll for Result
        start_time = time.time()
        while True:
            if task.ready():
                if task.successful():
                    result = task.result
                    elapsed = time.time() - start_time
                    print(f"\n✅ SUCCESS! (Took {elapsed:.2f}s)")
                    print("="*60)
                    print(json.dumps(result, indent=4, default=str))
                    print("="*60)
                else:
                    print("\n❌ TASK FAILED")
                    # task.result contains the exception if failed
                    print(f"Error: {task.result}")
                break
            else:
                # Show a little spinner or dot to indicate waiting
                print(".", end="", flush=True)
                time.sleep(1)
                
    except Exception as e:
        print(f"\nError dispatching task: {e}")
        print("Ensure Redis is running and you are executing this in the correct environment.")

if __name__ == "__main__":
    main()
