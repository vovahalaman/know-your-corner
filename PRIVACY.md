# Personal data: notes for the team

Visitors read `/privacy` (`frontend/src/Legal.tsx`). This file is our own record (GDPR article 30) and says what to do. Change both, and the code, together.

**Responsible together (article 26):** Volodymyr Khalaman, Martin Rodriguez, Nick Hülsmeyer. Volodymyr runs the online app and its accounts, and answers requests. Each of us can be asked.

**Whose data:** visitors, mostly students, and people named in a contract, such as a landlord.

| Data | Purpose and legal basis | Where | Deleted by |
| --- | --- | --- | --- |
| Chats, saved places, remembered campus, budget and lifestyle | The service, 6(1)(b) | MongoDB Atlas, Paris | MongoDB after 12 months (`KEEP` in `db.py`), or the user |
| Conversation at Gemini, with the first name of a logged-in user | The service, 6(1)(b) | Google Cloud, `eu` | Google after 7 days |
| Contract PDF and its results | Consent, 6(1)(a) | Gemini, `eu`. The PDF is not stored. Results are part of the conversation | Google after 7 days |
| Logs of questions and answers | Finding mistakes, 6(1)(f) | Langfuse, Ireland | `tracing.py` after 14 days (`KEEP_DAYS`), or with the chat |
| Google account number, name, picture address | Login, 6(1)(b) | Signed cookie. The number is also in MongoDB | Cookie: 14 days after the last visit |
| Question counter, with a hash of the IP address | Limiting costs, 6(1)(f) | MongoDB Atlas, Paris | MongoDB after 2 days |
| Server logs with the IP address | Safety, 6(1)(f) | Google Cloud Logging | Google after 30 days |

**Protection:** https only, passwords in Secret Manager, every database query filters on the user's own number, the login cookie is signed, contract contents are kept out of the logs except in the guide's answers.

**Agreements with the companies that store data for us (article 28):** they are part of the terms we accepted with each account. Keep a copy of each: [Google Cloud](https://cloud.google.com/terms/data-processing-addendum), [MongoDB](https://www.mongodb.com/legal/dpa), [Langfuse](https://langfuse.com/dpa).

**Age:** Google's terms for Gemini don't allow apps for people under 18.

## Someone asks about their data

Answer within one month, free of charge.

- **Copy or delete:** they can do it in the chat, in the menu next to their name.
- **They can't log in, or were a guest:** find the conversation in Langfuse by the time and topic they give, and delete it there.
- Check that it is really them. For a login, let them do it in the app instead of asking for ID.

## Data leaks

1. Stop the leak: change the leaked password, or stop the app.
2. Write down what happened, whose data, and what we did.
3. Tell [CNPD](https://www.cnpd.pt/) within 72 hours, unless a risk for people is unlikely. If the risk is high, also tell the people.
