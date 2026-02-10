import json
from celery.result import AsyncResult
from celery_app import celery

def fetch_result_anytime():
    print("\n=== Itinerary Retriever ===")
    print("Paste the Task ID you received earlier to see the result.")
    print("(Or press Enter to use the last run Task ID)\n")
    
    task_id = input("Enter Task ID: ").strip()
    
    if not task_id:
        try:
            with open("last_task_id.txt", "r") as f:
                task_id = f.read().strip()
            print(f"Found last Task ID: {task_id}")
        except FileNotFoundError:
            print("Error: No Task ID provided and 'last_task_id.txt' not found.")
            return

    if not task_id:
        print("Error: Task ID cannot be empty.")
        return

    # Connect to Redis and look for the specific task
    result = AsyncResult(task_id, app=celery)

    print(f"\n--- Status for Task {task_id} ---")
    print(f"State: {result.state}")

    if result.state == 'SUCCESS':
        print("\n✅ ITINERARY READY!")
        print("="*60)
        # result.result contains the actual return value from the clustering function
        print(json.dumps(result.result, indent=4, default=str))
        print("="*60)
    elif result.state == 'PENDING':
        print("\n⏳ Task is waiting or unknown (check if ID is correct).")
    elif result.state == 'STARTED' or result.state == 'RETRY':
        print("\n⚙️ Task is currently running...")
    elif result.state == 'FAILURE':
        print("\n❌ Task failed.")
        print(f"Error: {result.result}")

if __name__ == "__main__":
    fetch_result_anytime()
