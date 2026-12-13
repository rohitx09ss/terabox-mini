# TeraBox Telegram Mini App (starter project)

## Important
This ZIP contains the Telegram bot + Mini App interface, Telegram Web App authentication,
60-minute session handling, player, and save button.

It does NOT contain a TeraBox resolver. TeraBox share links are not direct MP4 URLs.
To play a shared link, configure a resolver you are authorized to use that accepts
`{"url":"TERABOX_SHARE_URL"}` and returns `{"url":"HTTPS_DIRECT_MEDIA_URL"}`.
The resolver should enforce public-share access and allowlist its output media hosts.

## Run locally in Termux
1. Install Python in Termux:
   `pkg update && pkg upgrade -y`
   `pkg install python -y`
2. Unzip this project and enter the folder:
   `cd terabox-mini`
3. Install dependencies:
   `pip install -r requirements.txt`
4. Edit `main.py`:
   - Set `BOT_TOKEN` to your BotFather token.
   - Set `WEBAPP_URL` to your public HTTPS tunnel/domain.
5. Optional resolver:
   `export RESOLVER_URL="https://your-authorized-resolver.example/api/resolve"`
6. Start:
   `python main.py`

## Telegram setup
In BotFather, use `/setmenubutton` or configure a Web App button. The /start command
in this project also sends a Mini App launch button. `WEBAPP_URL` must be HTTPS.

## Local testing
A Telegram Mini App requires a Telegram launch context and HTTPS. For local development,
use an HTTPS tunnel to port 8000, then put that HTTPS URL in `WEBAPP_URL`.
Keep the tunnel running while testing.

## Security / deployment notes
- Never share your bot token. If exposed, regenerate it with BotFather.
- This starter stores sessions in memory; restarting the process clears them.
- For public deployment, use persistent session storage, rate limiting, resolver host
  allowlisting, and a production HTTPS domain.
- The save button depends on browser CORS and media-host download permissions.
- Session expiry prevents new playback requests in this app; it cannot revoke a media
  URL already copied or cached by a browser.
