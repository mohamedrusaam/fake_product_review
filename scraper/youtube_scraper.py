import re
from urllib.parse import urlparse, parse_qs
from googleapiclient.discovery import build
import streamlit as st
def get_video_id_from_url(url):
    """
    Extracts the YouTube video ID from various URL formats.
    
    Args:
        url (str): The full YouTube video URL.
        
    Returns:
        str or None: The video ID if found, otherwise None.
    """
    # Standard URL format: https://www.youtube.com/watch?v=dQw4w9WgXcQ
    if 'watch?v=' in url:
        query = urlparse(url)
        return parse_qs(query.query).get('v', [None])[0]
    
    # Shortened URL format: https://youtu.be/dQw4w9WgXcQ
    match = re.search(r'youtu\.be\/([a-zA-Z0-9_-]{11})', url)
    if match:
        return match.group(1)

    # If the URL format is not recognized, return None
    return None

def get_youtube_comments(video_id, api_key):
    """
    Fetches comments from a YouTube video using the official API.

    Args:
        video_id (str): The ID of the YouTube video.
        api_key (str): Your valid Google YouTube Data API key.

    Returns:
        list: A list of comment strings.
    """
    # Placeholder comments for a graceful fallback if API key is not provided.
    if not api_key:
        print("No API key provided. Returning placeholder comments.")
        return [
            "This is the best review ever, thank you for making it!",
            "Wow, very helpful video! I'm going to buy this now.",
            "This is an advertisement, not a review.",
            "I love this product. It's so amazing. It's just a good product.",
            "I'm pretty sure this reviewer was paid. This is not a real review.",
            "Great video, but I think the product is overpriced.",
            "I disagree with this review, my experience was completely different.",
            "Good review. I will buy this product for my daughter.",
            "I got this product for free and it's a paid promotion.",
            "I just wanted to say thank you for the helpful insights.",
            "My cousin is the reviewer and I will say he is an honest person.",
            "This video looks staged, definitely a fake review.",
            "I love this product and the whole experience. Amazing."
        ]

    try:
        # Build the API service.
        youtube = build('youtube', 'v3', developerKey=api_key)

        comments = []
        next_page_token = None

        # Loop through pages of comments (API returns max 100 results per call).
        while True:
            # Call the API to get a list of comment threads.
            request = youtube.commentThreads().list(
                part="snippet",
                videoId=video_id,
                maxResults=100,
                pageToken=next_page_token
            )
            response = request.execute()
            
            for item in response['items']:
                comment = item['snippet']['topLevelComment']['snippet']['textDisplay']
                comments.append(comment)

            # Check if there are more pages of comments.
            next_page_token = response.get('nextPageToken')
            if not next_page_token:
                break

        print(f"Successfully fetched {len(comments)} comments from YouTube.")
        return comments
        
    except Exception as e:
        print(f"Error fetching YouTube comments: {e}")
        print("Returning placeholder comments instead.")
        return [
            "This is the best review ever, thank you for making it!",
            "Wow, very helpful video! I'm going to buy this now.",
            "This is an advertisement, not a review.",
            "I love this product. It's so amazing. It's just a good product.",
            "I'm pretty sure this reviewer was paid. This is not a real review.",
            "Great video, but I think the product is overpriced.",
            "I disagree with this review, my experience was completely different.",
            "Good review. I will buy this product for my daughter.",
            "I got this product for free and it's a paid promotion.",
            "I just wanted to say thank you for the helpful insights.",
            "My cousin is the reviewer and I will say he is an honest person.",
            "This video looks staged, definitely a fake review.",
            "I love this product and the whole experience. Amazing."
        ]

if __name__ == '__main__':
    # Now you can use a full URL instead of just the video ID
    youtube_url = 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
    
    # Place your API key here
    api_key = st.secrets["youtube_api_key"]

    video_id = get_video_id_from_url(youtube_url)
    if video_id:
        comments = get_youtube_comments(video_id, api_key)
        for comment in comments:
            print(comment)
    else:
        print("Could not extract video ID from the URL.")
