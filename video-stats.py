import requests
import json
import os
from dotenv import load_dotenv
from datetime import date
from helper.variable import CHANNEL_HANDLE,MAX_Results

load_dotenv(dotenv_path="./.env")

API_KEY = os.getenv("API_KEY")

def get_data(URL):
    response = requests.get(URL)
    response.raise_for_status()  
    data = response.json()
    return data

def load_state():
    file_path = "./helper/state.json"

    if not os.path.exists(file_path):
        return {"last_published_at": None}

    try:
        with open(file_path, "r") as f:
            content = f.read().strip()

            if not content:
                return {"last_published_at": None}

            return json.loads(content)

    except json.JSONDecodeError:
        print("state.json is corrupted. Resetting state...")
        return {"last_published_at": None}
    
def save_state(last_published_at):
    with open("./helper/state.json", "w") as f:
        json.dump({"last_published_at": last_published_at}, f)

def get_channel_playlist_id():
    try:
        URL = f"https://youtube.googleapis.com/youtube/v3/channels?part=contentDetails&forHandle={CHANNEL_HANDLE}&key={API_KEY}"

        data = get_data(URL)
        print("data:",data)

        channel_items = data["items"][0]
        channel_playlist_id = channel_items["contentDetails"]["relatedPlaylists"]["uploads"]

        print(json.dumps(data, indent=4))
        print(f"Channel Playlist ID: {channel_playlist_id}")

        return channel_playlist_id
    
    except requests.exceptions.RequestException as e:
        raise e
    
def get_video_ids_from_playlist(playlist_id):
    BASE_URL = f"https://youtube.googleapis.com/youtube/v3/playlistItems?part=contentDetails&maxResults={MAX_Results}&playlistId={playlist_id}&key={API_KEY}"

    video_ids=[]
    pageToken = None

    try:
        while True:
            URL = BASE_URL
            if pageToken: 
                URL +=f"&pageToken={pageToken}"

            data = get_data(URL)

            for item in data.get("items", []):
                video_id = item["contentDetails"]["videoId"]
                video_ids.append(video_id)

            pageToken = data.get("nextPageToken")
            if not pageToken:
                break

        print(f"Total Video IDs Retrieved: {len(video_ids)}")
        return video_ids

    except requests.exceptions.RequestException as e:
        raise e

def get_videos_data(video_ids):
    extracted_video_data = []
    state = load_state()
    last_published = state.get("last_published_at")

    latest_timestamp = last_published

    def batch_list(lst,batch_size):
        for video_id in range(0, len(lst), batch_size):
            yield lst[video_id:video_id + batch_size]
        
        try:
            for batch in batch_list(video_ids, MAX_Results):
                video_ids_str = ",".join(batch)
                URL = f"https://youtube.googleapis.com/youtube/v3/videos?part=contentDetails&part=statistics&part=snippet&id={video_ids_str}&key={API_KEY}"
                
                data = get_data(URL)

                for item in data.get("items", []):
                    published_at = item["snippet"]["publishedAt"]

                    if published_at <= last_published:
                        continue

                    video_data = {
                        "videoId": item["id"],
                        "title": item["snippet"]["title"],
                        "publishedAt": item["snippet"]["publishedAt"],
                        "duration": item["contentDetails"]["duration"],
                        "viewCount": item["statistics"].get("viewCount"),
                        "likeCount": item["statistics"].get("likeCount"),
                        "commentCount": item["statistics"].get("commentCount")
                    }

                    extracted_video_data.append(video_data)

                    if not latest_timestamp or published_at > latest_timestamp:
                        latest_timestamp = published_at
        except requests.exceptions.RequestException as e:
            raise e
        

    if latest_timestamp:
        save_state(latest_timestamp)

    return extracted_video_data


def save_to_json(extracted_data):
    file_path = f"./data/YT_video_data_{date.today()}.json"
    with open(file_path, "w", encoding="utf-8") as json_file:
        json.dump(extracted_data, json_file, indent=4,ensure_ascii=False)

if __name__ == "__main__":
    playlist_id = get_channel_playlist_id()
    videos_id = get_video_ids_from_playlist(playlist_id)
    videos_data = get_videos_data(videos_id)
    save_to_json(videos_data)
