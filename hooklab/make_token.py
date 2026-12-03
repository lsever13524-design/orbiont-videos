"""
Optional, one time: lets the Hook Lab read watch % from YouTube Analytics.
1. pip install google-auth google-auth-oauthlib
2. Put your OAuth client file (Google Cloud > APIs & Services > Credentials > OAuth client ID, type "Desktop app")
   next to this file as client_secret.json. Enable "YouTube Analytics API" in the same project.
3. python make_token.py   -> a browser opens, log in with the Google account that owns the channel.
It writes youtube_token.json. Without it, the Hook Lab still works using views only.
"""
from google_auth_oauthlib.flow import InstalledAppFlow
SCOPES = ["https://www.googleapis.com/auth/yt-analytics.readonly", "https://www.googleapis.com/auth/youtube.readonly"]
flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0)
open("youtube_token.json", "w").write(creds.to_json())
print("Saved youtube_token.json")
