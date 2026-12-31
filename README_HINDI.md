# Gurukrupa Education – AI Inbound & Outbound Calling Dashboard

## Project mein kya hai?
- Dashboard: enquiry aur call counters
- Student Enquiries: student details add aur view
- Call History: inbound/outbound call records
- Demo call form: sample call record create karta hai
- Flask inbound webhook: `/voice/inbound` par basic Twilio-compatible XML greeting

## VS Code mein run kaise karein (Windows)
1. ZIP extract karein.
2. VS Code mein `ai_inbound_outbound_gurukrupa` folder open karein.
3. Terminal > New Terminal kholein.
4. Virtual environment banayein:
   `py -m venv venv`
5. Activate karein:
   `venv\\Scripts\\activate`
6. Packages install karein:
   `pip install -r requirements.txt`
7. App run karein:
   `py app.py`
8. Browser mein kholein: `http://127.0.0.1:5000`

Database `gurukrupa_ai.db` automatically create hoga. Demo ke liye MySQL install karna zaroori nahi.

## Important: Real AI calling abhi connected nahi hai
Yeh working academic prototype hai. Dashboard aur database locally kaam karte hain, lekin “Create demo call record” real phone call nahi karta. Real inbound/outbound calling ke liye:
- Twilio (ya approved telephony provider) account aur phone number
- Public HTTPS webhook URL (deployment/tunnel)
- AI voice/conversation provider and secure API credentials
- Outbound calls se pehle student consent, opt-out aur applicable telecom/privacy compliance

`/voice/inbound` abhi basic greeting deta hai, full conversational AI nahi. API keys ko source code mein hard-code na karein.

## Main routes
- `/` Dashboard
- `/chat` Browser audio + video AI chat
- `/enquiries` Student enquiries
- `/calls` Call history
- `/voice/inbound` Demo inbound voice webhook
- `/api/health` Health check

## Twilio + OpenAI real calling setup

Windows PowerShell mein environment variables set karein:

```powershell
$env:TWILIO_ACCOUNT_SID="your_twilio_account_sid"
$env:TWILIO_AUTH_TOKEN="your_twilio_auth_token"
$env:TWILIO_PHONE_NUMBER="+91XXXXXXXXXX"
$env:OPENAI_API_KEY="your_openai_api_key"
$env:PUBLIC_BASE_URL="https://your-public-domain"
```

Twilio purchased number par webhook configure karein:

- Voice webhook: `https://YOUR-DOMAIN/voice/inbound`
- Method: `POST`
- Outbound calls: Dashboard par student phone aur consent ke saath `Place AI outbound call` select karein.
- Public URL ke liye deployed HTTPS domain ya temporary `ngrok http 5000` use kiya ja sakta hai.

API keys terminal/environment mein securely rakhein; source code ya Git mein add na karein.

## Suggested next integration
Twilio inbound webhook ko `https://YOUR-DOMAIN/voice/inbound` par set karein. Outbound calls ke liye server-side provider API integration aur AI dialogue workflow implement karna hoga. Production se pehle authentication, role permissions, encryption, consent logs, error handling aur testing add karein.
