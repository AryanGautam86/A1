# How to use A1

A1 is a voice and chat assistant. You ask, and A1 searches, shows, opens and does things for you.
This page has everything you need to know to use it.

## 1. Start A1

- Double-click **Start A1** in the A1 folder. It opens http://localhost:8000 by itself.
- Keep the black **A1** window open. Closing it stops A1. You can minimise it.
- Use **Edge** or **Chrome**. The browser inside VS Code cannot use the microphone.
- If the page says A1 is not running, double-click **Start A1** again.

## 2. Your account

- Everyone makes their own account with **Sign up**: name, email and password.
- Your chats, files, memory, connections and linked laptop are yours only. Other people cannot see them.
- You stay logged in for 30 days. After 5 wrong passwords, the account waits for one minute.
- **Forgot password?** sends a code to your email, but only if the email is set up in `backend/.env`.
  Until then, the code is written in the file `data/reset-code.txt`.

## 3. Choose a mode

After you log in, choose one of two modes. You can switch at any time with the A1 logo at the top.

| | Normal mode | Voice mode |
|---|---|---|
| Like | ChatGPT | Alexa |
| You | Type, or click the mic and speak | Say "A1", then ask |
| A1 | Writes the answer in the chat | Says the short answer and shows the result |
| Saved in Recents | Yes | No |

## 4. Voice mode

1. Click **Voice mode** and allow the microphone.
2. Say **"A1"**, then your question. You hear a short beep when A1 is listening.
3. Stop talking. After a short pause, A1 answers aloud and shows the result.

The result shows the question, the answer, a photo with city, state and country, maps or charts, and the websites it came from. Click a website to check it.

| Say | What happens |
|---|---|
| "A1, stop" | A1 stops talking at once |
| "A1, close it" | Clears the result from the screen (or click **Close**) |
| "A1, yes" / "A1, no" | Answers a question or approves a small action |
| "A1, approve" / "A1, reject" | Sends or keeps back a WhatsApp message that A1 typed |
| Just answer | When A1 asks you something, you do not need to say "A1" first |

Try these:
- "A1, what are the timings and ticket price of the Taj Mahal?"
- "A1, what is the latest news about ISRO?"
- "A1, show me the Eiffel Tower"
- "A1, find a café near me"
- "A1, remember that I like mango tea"

Good to know:
- Until you say "A1", the sound stays on your computer. Only what you say after "A1" is sent to be turned into text.
- Keep the A1 page open. A1 hears you only while the page is open.
- A1 speaks a little faster than normal. The screen shows more details than A1 says.

## 5. Normal mode

- Type a message and press **Enter**, or click the mic, speak, and click it again. Check the words, then press Enter.
- Turn on **Read aloud** if you also want to hear the answers.
- **Sidebar:** recent chats, search by title, and **Files**, **Memory**, **Connections** and **Agents and activity**. Hide it with the sidebar button.
- Click the **⋯** button next to a chat in **Recents** to **Rename** or **Delete** it.
- **Private chat** (button at the top) is not remembered and does not appear in Recents.
- To ask about a file (PDF, Excel, CSV or TSV), add it with the **+** button in the chat, then ask.
- The browser's Back and Forward buttons work.

## 6. Open websites, apps, Settings and folders

| Say or type | What opens |
|---|---|
| "A1, open YouTube" / "A1, open Google" | The website, in a new tab |
| "A1, search YouTube for lofi music" | The search on that website |
| "A1, open Chrome" / "open WhatsApp" / "open Calculator" | The app |
| "A1, show me the settings of this computer" | Windows Settings |
| "A1, open Wi-Fi settings" (also Bluetooth, Display, Sound, Battery…) | That Settings page |
| "A1, open Downloads" (also Documents, Desktop, Pictures, Music, Videos, This PC, Recycle Bin) | That folder |

**On the computer where A1 runs** (where you double-clicked **Start A1**), all of this works at once, with nothing to set up. Websites open in your normal browser.

**From another device**, such as a phone or another computer:
- Apps, Settings and folders open on the linked laptop (section 7).
- Websites open in a new tab of that device. The first time, the browser may block it. Then A1 shows an **Open** button. To skip this next time, click the blocked pop-up sign in the address bar and choose **Always allow** for A1.

After A1 is updated and started again, an open A1 page reloads itself.

### Keep going after opening

| First say | Then say | What happens |
|---|---|---|
| "A1, open YouTube" | "A1, search Kishore Kumar songs" | Searches on YouTube, not on the whole web |
| "A1, open Amazon" (also Google, Flipkart, Wikipedia) | "A1, search running shoes" | Searches on that website |
| Anything | "A1, play Tum Hi Ho" | Plays the song on YouTube (see below) |
| A song is playing | "A1, pause the song" / "A1, play" | Pauses the song that is playing, or plays it again |
| A song is playing | "A1, next song" / "A1, previous song" | Goes to the next song. A single YouTube video has no next song, so A1 then plays a similar one |
| Anything | "A1, volume up" / "A1, volume down" | Louder or softer by 10%. "A lot" means 20% |
| Anything | "A1, set the volume to 30" / "A1, mute" / "A1, unmute" | Changes the sound |
| Anything | "A1, set a timer for 10 minutes for the rice" | When the time is up, the computer plays a sound and shows "Time is up: rice" on top of every window. Timers stop if A1 is closed |
| A timer is running | "A1, how much time is left?" / "A1, cancel the rice timer" / "A1, cancel the timer" | Says the time left on each timer, or stops one. Without a name, every timer stops |
| Anything | "A1, write buy milk and eggs in Notepad" / "A1, make a note: call Ravi at 5" | Writes exactly your words in a new Notepad note, saved in Documents\A1 notes. It never changes a note that is already there |
| Anything | "A1, send hello to Riya College on WhatsApp" / "A1, WhatsApp +91 98765 43210: I will be late" | Types the message in WhatsApp, then asks you for a final confirmation (see below) |
| Anything | "A1, call Rahul" / "A1, call +91 98765 43210" / "A1, video call Rahul" | Starts the WhatsApp call at once |
| A call is going on | "A1, end the call" | Hangs up |
| Anything | "A1, how much battery is left?" / "A1, is my laptop charging?" | Says the battery percent, whether it is charging, and the time left when Windows knows it |
| Anything | "A1, brightness up" / "A1, make the screen darker" / "A1, set the brightness to 60" | Brighter or darker by 10%, never below 5%. Works on laptop screens; most separate monitors do not allow it |

When A1 starts a new song, it first pauses the one that is playing, so two songs never play at once. Pause, play and next work for YouTube, Spotify and other players that show their controls in Windows. "Pause" pauses everything that plays.

"Search" right after opening a website searches that website. At other times, "search" makes A1 look on the internet and show the result (section 4).

**Playing a song:** A1 opens the first YouTube result in a new browser window, and it starts playing by itself. A1 cannot see which video it is, so now and then it may be a different version of the song. Say the singer or film too, such as "A1, play Tum Hi Ho from Aashiqui 2".

Websites open in a new window of your default browser (Edge, Chrome, Brave, Vivaldi, Opera or Firefox), so they come to the front. A video in a hidden tab would not start.

Optional: with a free YouTube key, A1 picks the video through YouTube itself. Put it in `backend/.env` as `YOUTUBE_API_KEY=...` (Google Cloud: enable **YouTube Data API v3**, then **Credentials**, **Create credentials**, **API key**).

**WhatsApp messages** need the WhatsApp app, signed in, on the computer where A1 runs or on your linked laptop (section 7).
1. A1 opens the chat with exactly that name (or that number) and **types the message there**. It is not sent yet.
2. Then A1 shows a final confirmation card with the chat and the exact message. Check it, also in WhatsApp.
3. **Approve** sends it. **Reject** leaves it unsent in WhatsApp's box. **Edit** types the new text instead.
4. Before it presses Send, A1 checks that the box in that chat still holds exactly the confirmed text. If anything is different, it sends nothing and tells you.
5. **In Voice mode** A1 reads the message out and says "Say approve to send it, or reject". Then it listens without "A1": say **"approve"** (or "send it") to send, or **"reject"**. Later you can still say "A1, approve". A plain "yes" is not enough for a message, so that a yes meant for something else never sends one. Emails and other big actions still need a click.

Say the name as it is in WhatsApp. Speech is sometimes spelt differently ("Ria" for "Riya"): for a message, if exactly one chat has a name like it, A1 types it there and says that chat's name, so you can check before approving. For a call A1 asks "Did you mean …?" instead, because a call starts at once. If several chats have a name like the one heard, A1 sends nothing and asks "Did you mean …?".

**WhatsApp calls** start at once, without a card: "A1, call Rahul" or "A1, call +91 98765 43210" (a number is called through WhatsApp; a laptop cannot make normal phone calls). A1 clicks once on the chat in WhatsApp's search (the mouse moves for a moment), checks that the open chat is that person, then presses WhatsApp's call button. "A1, end the call" hangs up. Only after A1 has read a web page or an email in the same chat does it ask "yes?" first, so that a web page cannot make A1 call someone.

Typing and calling take 15 to 40 seconds. Do not use WhatsApp during that time.

**Other work inside an app**, such as clicking buttons, A1 needs the laptop program with **Open and control** for that app (section 7), and you approve it with a click. Websites inside the browser cannot be clicked or typed in by A1. This is for safety.

## 7. The A1 laptop program (Windows)

It is needed for clicking and typing inside apps, and for opening things or changing the sound from another device. Opening things, media, volume, brightness, timers and the battery on the computer where A1 runs work without it.

**On any Windows laptop (also a friend's, with A1 on the internet):**
1. In A1, open **Connections** and choose **Link this laptop**.
2. Click **download A1 laptop** and open the file. Windows may say "Windows protected your PC", because the program is new and not signed: click **More info**, then **Run anyway**.
3. Check A1's address in its window (for example `a1-vcej.onrender.com`), type the code from A1's page, and click **Link**.
4. Keep its window open (you can minimise it). For WhatsApp, the WhatsApp app must be on that laptop and signed in.

Each person links their own laptop to their own account. A1 then sends that person's WhatsApp messages and calls from their laptop only.

**With A1's code folder:** once run `backend\.venv\Scripts\python -m pip install -r companions\windows\requirements.txt`, then double-click `companions\windows\start.cmd` instead of the download. It links to the A1 on this computer.

If something goes wrong, the laptop program writes the errors to `%LOCALAPPDATA%\A1\companion-errors.txt`.

After an update of A1, close the laptop program and start it again, so that it knows the new commands.

**Which apps A1 may open**
- Every app can be opened by its name.
- Risky apps are always blocked: banking, payments, password managers and Command Prompt.
- To stop A1 from opening an app: choose it in the laptop window and click **Not allowed**.
- To let A1 also click and type in an app: choose **Open and control**. Browsers, code editors and Settings can only be opened, never controlled.

**Stop at any time:** click **Stop** in A1 or in the laptop window, or press **Ctrl + Alt + Esc**.

## 8. Approvals: A1 asks before it acts

| Kind of action | What A1 does |
|---|---|
| Reading, searching, showing | Just does it |
| Small actions, such as opening an app | Just does it, and writes it in the activity list |
| Changes, such as a calendar event | Asks first. Say "A1, yes" or click **Approve** |
| Sending, deleting, controlling the laptop | Asks first. Only a click on the screen counts |

After A1 has read a web page or an email in the same chat, it asks before every action, even opening something. This stops a web page from giving A1 orders.

## 9. Connections

Open **Connections** in Normal mode.

- **Google** (Gmail, Calendar, Drive): set up once, see the README. Google ends the sign-in after 7 days while the app is in testing. Then choose **Connect again**.
- **Figma:** paste a personal access token on the Connections page, never in the chat.
- **Laptop:** see section 7.

## 10. Limits and things to know

- **Free AI:** A1 uses Groq's free plan, about 100 questions a day for each AI model, shared by everybody on this A1. When it is used up, A1 says "The free AI models are busy or at their limit". Wait a while, or try again the next day.
- **Speed:** a spoken answer takes about 8 to 13 seconds. It is slower when the free AI is busy.
- **Check important facts:** A1 reads websites and can still get something wrong. Open the website before you pay or travel.
- **Photos** come from Wikipedia, only for well-known places, people and things.
- **App names:** say the name as it is on the computer. "VS Code" is not found, but "Visual Studio Code" is.
- **Windows only:** opening apps, Settings and folders works on Windows only for now, not on a Mac.
- **Other computers:** each computer runs its own A1. Do not give `backend/.env` to other people; it opens the whole database.
- **Not tested yet:** Hindi speech, "A1, stop" over loudspeakers, and sending email with a real Google account.

## 11. If something does not work

| Problem | What to do |
|---|---|
| The page does not open | Double-click **Start A1** |
| "Voice mode cannot start" | Use Edge or Chrome, allow the microphone, then click **Try again** |
| A1 does not hear "A1" | Speak clearly, closer to the microphone, and say "A1" first |
| "The free AI models are busy" | Wait a few minutes, or try tomorrow |
| "A1 can open apps … only on the computer where A1 runs" | Use A1 on that computer, or start the A1 laptop program and link it (section 7) |
| A website or app does not open | Reload the A1 page once (F5). On another device, click the **Open** button and allow pop-ups for A1 |
| An app is not found | Say its full name, or check that it is not **Not allowed** in the laptop window |
