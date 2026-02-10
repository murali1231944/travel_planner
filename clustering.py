import pandas as pd
from k_means_constrained import KMeansConstrained
import numpy as np
import json
import math
import poi_get
from celery_app import celery

@celery.task
def generate_itinerary_task(city: str, num_days: int, mandatory_places: list, preferences: list, dislikes: list, budget_type: str = "Standard"):
    """
    A Celery task that runs the full clustering and itinerary generation process.
    Includes dynamic budget estimation based on city tier.
    """
    print(f"--- [Celery Task] Starting itinerary generation for {city} ---")

    # --- 0. Budget Calculation (The Efficient Way) ---
    # Base cost per person per day (in INR)
    TIER_1_CITIES = ["mumbai", "delhi", "bangalore", "hyderabad", "chennai", "kolkata"]
    TIER_2_CITIES = ["udaipur", "jaipur", "pune", "ahmedabad", "goa", "kochi", "chandigarh", "lucknow"]
    
    city_lower = city.lower().strip()
    
    if any(t in city_lower for t in TIER_1_CITIES):
        base_cost = 3000
    elif any(t in city_lower for t in TIER_2_CITIES):
        base_cost = 2000
    else:
        base_cost = 1500 # Tier 3 / Default

    # Multipliers
    budget_multipliers = {
        "Basic": 1.0,
        "Economy": 1.5,
        "Standard": 2.0,
        "Premium": 2.5,
        "Luxury": 3.0
    }
    
    # Default to Standard (2.0) if type not found
    multiplier = budget_multipliers.get(budget_type, 2.0)
    
    estimated_daily_cost = base_cost * multiplier
    total_trip_cost = estimated_daily_cost * num_days

    print(f"--- [Celery Task] Budget: {budget_type} | Base: {base_cost} | Est. Daily: {estimated_daily_cost} ---")


    # --- 1. Get Data from External Source ---
    input_data = poi_get.run_travel_planner_external(
        city,
        num_days,
        mandatory_places,
        preferences,
        dislikes
    )

    # Configuration
    K = num_days  # Number of Days (Clusters)

    # --- 2. Data Preparation ---
    if not input_data or not input_data.get('places'):
        print("--- [Celery Task] Error: No places data received from poi_get. ---")
        return {"error": "Failed to retrieve place data."}

    df = pd.DataFrame(input_data['places'])
    total_places = len(df)

    if total_places < K:
        print(f"--- [Celery Task] Error: Not enough places ({total_places}) for the number of days ({K}). ---")
        return {"error": f"Not enough places found in {city} to plan a {K}-day trip."}

    # Ensure required columns exist
    required_cols = ['score', 'is_mandatory', 'latitude', 'longitude', 'smart_score', 'id']
    for col in required_cols:
        if col not in df.columns:
            if col == 'is_mandatory': df[col] = False
            elif col in ['latitude', 'longitude', 'score', 'smart_score']: df[col] = 0.0
            elif col == 'id': df[col] = [f"missing_id_{i}" for i in range(len(df))]


    # Extract Features for Clustering
    X = df[['latitude', 'longitude']]

    # --- 3. Dynamic Constraint Calculation ---
    avg_places_per_day = total_places // K
    size_min = max(1, int(avg_places_per_day * 0.7)) 
    size_max = math.ceil(avg_places_per_day * 1.5)

    # Safety buffer for constraints
    if K * size_min > total_places:
        size_min = total_places // K
    if K * size_max < total_places:
        size_max = math.ceil(total_places / K) + 1

    # --- 4. Clustering ---
    try:
        clf = KMeansConstrained(
            n_clusters=K,
            size_min=size_min,
            size_max=size_max,
            random_state=42
        )
        df['cluster_label'] = clf.fit_predict(X)
        cluster_centers = clf.cluster_centers_
    except Exception as e:
        print(f"--- [Celery Task] Clustering failed: {e} ---")
        return {"error": "Clustering algorithm failed to converge."}


    # --- 5. Nearest Neighbors Calculation ---
    def get_nearest_clusters(current_cluster_id, all_centers, top_n=2):
        distances = []
        current_center = all_centers[current_cluster_id]
        
        for other_id, other_center in enumerate(all_centers):
            if current_cluster_id == other_id:
                continue
            dist = np.linalg.norm(current_center - other_center)
            distances.append((other_id, dist))
        
        distances.sort(key=lambda x: x[1])
        return [d[0] for d in distances[:top_n]]

    # --- 6. Constructing the Final Structured Output ---
    places_output = df.to_dict(orient='records')

    avg_center_lat = np.mean(cluster_centers[:, 0])
    avg_center_long = np.mean(cluster_centers[:, 1])
    centroid_output = {
        "avg_lat": float(avg_center_lat),
        "avg_long": float(avg_center_long)
    }

    clustering_output = {}
    grouped = df.groupby('cluster_label')

    for cluster_id, group_df in grouped:
        place_ids = group_df['id'].tolist()
        avg_score = round(group_df['smart_score'].mean(), 2) if 'smart_score' in group_df else 0
        mandatory_count = int(group_df['is_mandatory'].sum())
        nearest = get_nearest_clusters(int(cluster_id), cluster_centers, top_n=min(K-1, 2))
        
        clustering_output[str(cluster_id)] = {
            "place_ids": place_ids,
            "stats": {
                "avg_score": avg_score,
                "mandatory_count": mandatory_count,
                "nearest_clusters": nearest
            }
        }

    # --- 7. Final Assembly and Return ---
    final_structure = {
        "Places": places_output,
        "centroid": centroid_output,
        "clustering": clustering_output,
        "budget_estimate": {
            "city_tier": "Tier 1" if base_cost == 3000 else "Tier 2" if base_cost == 2000 else "Tier 3",
            "budget_type": budget_type,
            "per_person_per_day": estimated_daily_cost,
            "total_estimated_cost": total_trip_cost
        }
    }
    
    print(f"--- [Celery Task] Successfully generated itinerary for {city}. ---")
    return final_structure
