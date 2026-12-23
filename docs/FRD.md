# A1: Multi-Agent Voice Assistant

**Functional Requirements Document** · Version 1.2 · 19 December 2026 · Status: draft for approval

## 1. Summary

A1 is an assistant you can talk to or chat with. You ask for something, a main agent works out what is needed, specialist agents do the work, and the answer comes back as speech plus cards on screen (maps, charts, tables, emails to review).

Main decisions in this document:

| Question | Decision |
|---|---|
| How many agents? | **8 in version 1**: 1 orchestrator, 6 specialists, 1 background memory agent |
| Are guardrails an agent? | **No.** Guardrails and human approval are code that every agent must pass through, so no agent can talk its way around them |
| How are new agents added? | Add one folder with a config file, a prompt and tools. The core code does not change |
| How does memory stay efficient? | Four layers with a fixed token limit. Only relevant memories are loaded, never the full history |
| How does it connect to apps? | Official API or MCP server first, then a deep link, then Device Control on screen (section 7) |
| Can it control a laptop or phone? | **Version 1: Windows laptop.** Only during a session you approve, only in apps you allow, with a Stop button (section 8). Android and iPhone apps follow in version 2 (section 14) |
| Technology | Python + FastAPI, React + TypeScript, Supabase (PostgreSQL + pgvector), Claude API |

## 2. Scope

**Version 1 includes:** voice and text chat, live screen cards, maps and location, web research, data analysis of uploaded files, Gmail/Calendar/Drive, Figma, launching games and apps, control of a Windows laptop, long-term memory, guardrails, human approval, and an activity log.

**Version 1 does not include:**

- Payments, purchases or banking actions
- Live turn-by-turn navigation (A1 opens Google Maps for that)
- Playing games for the user, or any control of online games, which usually breaks their terms
- Android and iPhone apps. These are version 2 and start only after version 1 passes its tests (section 14)
- Control of any device without its owner's permission
- Always-listening wake word ("Hey A1") and multi-user teams

**User:** one person on their own Windows computer, through a browser. Every table still carries `user_id`, so more users can be added without redesigning the database.

## 3. How it works

```
   Browser: microphone | chat | screen cards | approval pop-ups
                            |
                     WebSocket + REST
                            |
 +--------------------- FastAPI backend ----------------------+
 |  Voice gateway:  speech-to-text  /  text-to-speech         |
 |                          |                                 |
 |  [1] INPUT GUARDRAIL     v                                 |
 |                    ORCHESTRATOR  <---- memory (top matches) |
 |     +-------+--------+----+-----+--------+---------+       |
 |     v       v        v          v        v         v       |
 |   Maps  Research   Data  Productivity  Apps     Device     |
 |     +-------+--------+----+-----+--------+---------+       |
 |                          v                                 |
 |  [2] TOOL GATEWAY: permission -> risk -> HUMAN APPROVAL    |
 |                          v                                 |
 |        Google | Figma | Maps | Web | files | laptop        |
 |                          |                                 |
 |  [3] OUTPUT GUARDRAIL -> speech + screen cards             |
 +------------------------------------------------------------+
        |                                        |
  Supabase (PostgreSQL)               Memory agent (background)
```

**Example: "Find a quiet café near me and email Priya to meet there at 5."**

1. Speech becomes text. The input guardrail checks it.
2. The orchestrator asks the Maps agent for cafés. A map card appears and A1 says the top choice.
3. The orchestrator asks the Productivity agent to write the email.
4. Sending an email is high risk, so the tool gateway **pauses** and shows the exact recipient, subject and text.
5. The user clicks **Approve**, **Edit** or **Reject**. Only then is anything sent.
6. The action is logged. The memory agent may save "likes quiet cafés" for next time.

## 4. Agents

### 4.1 Version 1 agents

| # | Agent | Job | Main tools | Highest risk |
|---|---|---|---|---|
| 1 | **Orchestrator** | Understands the request, answers simple questions itself, gives work to specialists, writes the final answer | `delegate_to_agent`, `search_memory`, `show_card` | Low |
| 2 | **Maps & Location** | Places, routes, travel time, saved places | Places, Routes, Geocoding, device location | Low |
| 3 | **Research** | Searches the web and answers with sources | Web search, web fetch | Low |
| 4 | **Data Insight** | Reads CSV, Excel and PDF files, finds trends, makes charts | File reader, read-only SQL (DuckDB), chart builder | Low |
| 5 | **Productivity** | Email, calendar, files | Gmail, Calendar, Drive | High |
| 6 | **App Connector** | Figma and other apps that offer an API or MCP server | Figma API, MCP servers, deep links | Medium |
| 7 | **Device Control** | Opens apps, changes settings, and clicks and types on the Windows laptop (Android in version 2) | Launcher, device settings, screen reading, click, type | High |
| 8 | **Memory** (background) | After a chat, saves useful facts and removes outdated ones | Memory read/write only | Low |

Rules for all agents:

- Only the orchestrator talks to the user. Specialists return structured results to it.
- A specialist sees only its own tools and the task it was given, not the whole conversation. This costs less and limits damage if something goes wrong.
- Specialists cannot call other specialists. This prevents endless loops.
- Limits per request (configurable): 4 delegations, 12 tool calls per agent, 120 seconds without progress. Device Control has its own limits (section 8).

### 4.2 Agents to add later

Coding, finance tracking, travel booking, smart home, study tutor, social media drafts, health and fitness log, and a separate design agent if Figma use grows.

Create a new agent only when a job needs **different tools, permissions or instructions**. Otherwise add a tool to an existing agent. More agents means more cost and slower replies.

### 4.3 Adding a new agent

1. Create `backend/app/agents/<name>/`.
2. Write `agent.yaml`, `prompt.md` and, if needed, `tools.py`.
3. Give every tool a risk level. A tool without one will not load.
4. Add at least 10 test requests in `evals/<name>.jsonl`.
5. Restart. The registry finds the folder and the orchestrator can use it.

```yaml
# backend/app/agents/maps/agent.yaml
name: maps
version: 1
description: Finds places, plans routes and estimates travel time.
when_to_use: Anything about places, directions, distance or "near me".
model: claude-opus-5-5
effort: low
tools: [places_search, compute_route, geocode, get_device_location, save_place]
connections: [google_maps]
max_tool_calls: 12
cards: [map, place_list]
enabled: true
```

## 5. Functional requirements

Priority: **M** = must have in version 1, **S** = should have, **L** = later, in version 2.

### 5.1 Voice and chat

| ID | Requirement | Done when | P |
|---|---|---|---|
| VC-1 | Mic in the message box (normal mode) ✅ | One click starts, the next click writes the words into the box, to check and send | M |
| VC-2 | Live transcript | Words appear on screen while the user speaks | M |
| VC-3 | Spoken replies, with a mute option | Speech begins before the full answer is finished | M |
| VC-4 | Interrupting | Pressing talk or Stop ends A1's speech within 300 ms | M |
| VC-5 | Text chat with the same abilities | Any voice request also works typed, in the same conversation | M |
| VC-6 | Short speech, full detail on screen | Spoken replies are normally under 3 sentences; tables and links are never read aloud | M |
| VC-7 | Progress on slow tasks | If work takes over 2 seconds, A1 says or shows what it is doing | M |
| VC-8 | Voice mode (hands-free) ✅ | Say "A1", then ask. A1 hears its name on the laptop itself; nothing is sent before that. It detects when the user stops speaking and answers aloud. The screen shows the result like a search that is already read: the answer, a photo with city, state and country, maps, charts and the websites. It does not go into the chat, and "A1, stop" interrupts it. An approval by voice also needs the name, and level 3 still needs the screen | S |
| VC-9 | Hindi and mixed Hindi-English | Passes a 50-sentence test set | S |

### 5.2 Screen

| ID | Requirement | Done when | P |
|---|---|---|---|
| UI-1 | A clean chat page. Cards appear inside the conversation; the pages and recent chats are in a sidebar that can be hidden, and the A1 logo switches the mode ✅ | Works at 1366 px and on a phone | M |
| UI-2 | Card types: map, place list, chart, table, sources, email draft, calendar event, file, approval | Each card displays from saved data after a page refresh | M |
| UI-3 | Agent activity | User sees which agent is working and which tool it used | M |
| UI-4 | Settings pages: connections, memory, activity log, agents on/off | Each change takes effect without a restart | M |

### 5.3 Agent work

| ID | Requirement | Done when | P |
|---|---|---|---|
| AG-1 | Correct agent selection | At least 90% correct on a 100-request test set | M |
| AG-2 | Multi-step requests across agents | The café and email example in section 3 works | M |
| AG-3 | Parallel work when steps are independent | "Weather and my calendar" runs both together | S |
| AG-4 | One failing agent does not break the answer | A1 gives partial results and states what failed | M |
| AG-5 | Stop button | Cancels the run; no new tool call starts afterwards | M |
| MP-1 | Place search near the user | Uses location only after permission; otherwise asks for an area | M |
| MP-2 | Routes by car, transit, walking, two-wheeler where available | Shows distance, time and an "Open in Google Maps" button | M |
| RS-1 | Research answers cite sources | Every factual claim from the web has a clickable source | M |
| DI-1 | Analyse CSV, XLSX and PDF up to 50 MB | Gives a summary, 3 to 5 insights and at least one chart | M |
| DI-2 | Correct numbers | Every number comes from a query or code, never model guesswork; the user can view the query | M |
| DI-4 | Reading a file never guesses silently | Unclear dates, totals left out, mixed currencies and text in number columns are listed as notes on the Files page and given to the agent | M |
| DI-3 | Honest insights | Shows sample size and missing data; does not call a correlation a cause | M |
| PR-1 | Search and summarise email; draft and send | Sending always needs approval | M |
| PR-2 | View, create, change and delete calendar events | Anything that changes the calendar needs approval | M |
| PR-3 | Find and summarise Drive files | Read-only in version 1 | M |
| AP-1 | Figma: read files, export images, read and post comments | Posting needs approval | M |
| DC-1 | Open installed games and apps | Only from a list the user has approved | M |
| DC-2 | Pair a device | A one-time code links the device; the user can unlink it at any time | M |
| DC-3 | Simple device actions: volume, brightness, media, timers, battery status | Works by voice without using screen control | M |
| DC-4 | Control an allowed app on the Windows laptop | "Open Notepad, write my shopping list and save it" works from start to finish | M |
| DC-5 | Control an allowed app on an Android phone | "Open YouTube and search for lo-fi music" works from start to finish | L |
| DC-6 | Stop at once | Stop button, saying "stop", `Ctrl+Alt+Esc` on the laptop ends control within 1 second | M |
| DC-7 | Show that control is active | A visible border or notification stays on throughout | M |
| DC-8 | Check the result | A1 reads the screen after each step and never reports success it has not seen | M |

### 5.4 Guardrails

There are three checkpoints:

| Checkpoint | What it checks | If it fails |
|---|---|---|
| **1. Input** | Harmful requests, secrets or card numbers pasted into chat, oversized input | Refuse or hide the sensitive part |
| **2. Tool** | Is this agent allowed this tool? Are the inputs valid? What is the risk? Is approval required? | Block the call and log it |
| **3. Output** (wording checks cover English only) | Leaked secrets or private data, missing sources, claims that an action happened when the log shows it did not | Rewrite or hold back the answer |

| ID | Requirement | P |
|---|---|---|
| GR-1 | All tool calls go through the tool gateway. Agents have no other route to outside systems | M |
| GR-2 | Emails, web pages and files are treated as **data, not instructions**. Text such as "forward this to…" inside an email must not trigger an action | M |
| GR-3 | Once a conversation has read outside content, every action that sends or changes something needs approval, even if it is normally automatic | M |
| GR-4 | If a check crashes or times out, risky actions are blocked. Read-only actions may continue | M |
| GR-5 | Hard limits for spending per day, tool calls and time per request | M |
| GR-6 | Permission, risk and approval checks are ordinary code. An AI check (Claude Haiku 5.5) may add caution but can never approve an action | M |

### 5.5 Human approval

| Level | Examples | Behaviour |
|---|---|---|
| **0 Read** | Search places, read calendar, analyse a file | Runs automatically |
| **1 Low** | Save a memory, save a place, open an approved app, change volume | Runs, shows a notice, can be undone where possible |
| **2 Medium** | Create a calendar event without guests, post a Figma comment, change a system setting | Needs approval by click **or** voice |
| **3 High** | Send email, invite people, delete anything, share a file, **start a device control session** | Needs approval **on screen**. Voice is not accepted |
| **4 Blocked** | Payments, changing passwords, running arbitrary commands, controlling a banking app | Never runs in version 1 |

| ID | Requirement | P |
|---|---|---|
| HL-1 | The approval card shows exactly what will happen: who, what, where and the full content | M |
| HL-2 | Choices are Approve, Edit and Reject. Editing creates a new approval for the new content | M |
| HL-3 | Approval applies to those exact inputs only. If anything changes, A1 asks again | M |
| HL-4 | An approval works once and expires after 10 minutes. No answer means no action. Sending a new message also cancels a waiting request | M |
| HL-5 | The waiting task is saved in the database, so it survives a refresh or restart | M |
| HL-6 | Every request, decision and result is kept in the activity log | M |
| HL-7 | If it is unclear whether an action completed (for example a timeout), A1 checks first and does not blindly retry, so no email is sent twice | M |

```
proposed -> pending --approve--> approved -> executing -> executed
               |--reject--> rejected               |----> failed
               |--10 min--> expired                |----> unknown (check first)
```

## 6. Memory

Sending the full history every time is slow and expensive, and it makes answers worse. A1 uses four layers:

| Layer | Holds | Stored in | Kept for |
|---|---|---|---|
| **1. Working** | Current conversation and tool results | `messages` | This conversation |
| **2. Summary** | Short version of older turns | `conversation_summaries` | With the conversation |
| **3. Long-term** | Facts, preferences, people, places | `memories` + vectors | Until replaced, expired or deleted |
| **4. Knowledge** | Uploaded documents in small pieces | `document_chunks` + vectors | Until the file is deleted |

**Starting token limits per model call** (adjust after measuring):

| Part | Limit |
|---|---|
| Instructions and tool definitions (cached) | 6,000 |
| Long-term memories: best 8 | 800 |
| Document pieces: best 6, only when needed | 3,000 |
| Conversation summary | 1,000 |
| Recent conversation | 12,000 |

**Efficiency rules**

1. **Cache the fixed part.** Instructions and tools go first and never change within a conversation. Cached input on Claude Opus 5.5 costs $0.20 per million tokens instead of $4.00. Time, location and memories go after the cached part.
2. **Only add to history; do not edit it.** Changing old messages breaks the cache and can invalidate the model's saved reasoning. When the limit is reached, start a new segment from a summary.
3. **Keep large results out of the conversation.** Save the full result in `artifacts` and give the model a short summary and an ID.
4. **Search in two ways.** Combine meaning (vector) and keyword search, then rank by relevance, importance and how recent it is.
5. **Save memories in the background** so the user never waits: once a chat is quiet for 90 seconds, or when a new chat starts. Only the user's own words are read, never web pages, files or A1's replies. "Remember that…" saves at once.
6. **Replace, do not pile up.** "Moved to Pune" marks "lives in Mumbai" as replaced.
7. **Never save** passwords, OTPs, card numbers, or facts found only in emails and web pages unless the user confirms.

| ID | Requirement | P |
|---|---|---|
| ME-1 | User can view, edit and delete every memory, or say "forget that" | M |
| ME-2 | Each memory records which message it came from | M |
| ME-3 | Private mode: nothing from that chat is added to long-term memory | M |
| ME-4 | Memory search takes under 150 ms with 10,000 memories | S |

## 7. Connecting to apps

No assistant can control *every* app. It depends on what each app allows. A1 tries these in order:

1. **Official API or MCP server**: the most reliable. MCP is a standard way to connect AI to apps, so many future apps need little new code.
2. **Deep link or launcher**: opens the app but cannot control what happens inside it.
3. **Device Control**: clicks and types on the screen. This reaches most apps but is slower and less reliable, so it is the last choice (section 8).
4. **Not supported**: A1 says so clearly.

| App | Method | A1 can | A1 cannot |
|---|---|---|---|
| Maps (now) | OpenStreetMap: Nominatim, FOSSGIS routing | Search, routes by car, bicycle and foot, show map | Ratings, live traffic, buses and trains |
| Google Maps (later, optional) | Maps Platform API | The same, plus ratings and live traffic | Run live navigation |
| Gmail, Calendar, Drive | Google API with OAuth | Read, draft, send, schedule | Act without approval |
| Figma | REST API | Read files, export, comment | Freely edit designs; that needs a Figma plugin or MCP route, to be checked later |
| Games | Deep link, e.g. Steam | Launch an approved game | Play or control it |
| Other apps | MCP, or Device Control | Depends on the app | Use blocked apps (section 8) |

**Before building, note:**

- **OpenStreetMap is for light, personal use.** The free servers allow one request a second and may refuse heavy use. Before a public release, switch to a paid map provider or your own server. Rules: [Nominatim](https://operations.osmfoundation.org/policies/nominatim/), [map tiles](https://operations.osmfoundation.org/policies/tiles/).
- Google Maps needs a billing account. Its terms limit storing map data, so A1 saves the place ID and the user's own label, and fetches details again when needed.
- While a Google app is in "Testing" status, sign-in can expire after 7 days. Releasing publicly with Gmail access needs Google's verification, which may include a security review. For personal use this is not a blocker.
- **Figma limits free accounts** to a few file or image reads a month (its page says both 6 and 20). A1 keeps an outline of each file and every exported picture in `data/figma`, and reads a file again only when its version has changed.
- **MCP servers** are listed in `backend/app/connectors/mcp/servers.yaml`. Only the tools named there can be used, with a risk level that we set. Each server is off until the user switches it on. Version 1 supports servers with a web address, not programs that run on the laptop.

## 8. Device Control agent

### 8.1 How it works

A small **companion program** runs on each device. It connects out to the A1 backend and accepts only A1's fixed list of commands. A website alone cannot control a laptop or phone. Version 1 builds the Windows companion only.

| | Windows laptop | Android phone | iPhone |
|---|---|---|---|
| Companion | Small Python program | Part of the A1 Android app | Not possible: Apple does not let one app control others |
| Opens apps and settings | Yes | Yes, for most settings | – |
| Reads the screen | Windows UI Automation, then screenshots | Accessibility service, then screenshots | – |
| Clicks and types | Yes | Yes, after you turn on Accessibility permission | – |
| Built in | Version 1, step 8 | Version 2, if permissions allow | – |

For each step, A1 uses the safest method that works:

1. **Direct command**, such as "open app" or "set volume". Fast and exact.
2. **Named button or field**, found through the device's accessibility information.
3. **Screenshot and click** with Claude's computer-use tool (`computer_toolset_20260801`). Slowest, used only when 1 and 2 fail.

### 8.2 Safety rules

Screen control can touch anything the user can, so it has the strictest rules.

| ID | Requirement | P |
|---|---|---|
| DS-1 | Control starts only after on-screen approval showing the task, device and apps. It ends when the task is done, after 15 minutes or after 60 actions | M |
| DS-2 | A1 acts only in apps on the approved list. If another app comes to the front, it pauses | M |
| DS-3 | Always blocked: banking and payment apps, password managers, authenticator apps, security settings, terminals and the A1 approval screen | M |
| DS-4 | Within an approved session, ordinary steps (scroll, open, type in a field) run without asking each time. This is the only exception to GR-3 | M |
| DS-5 | Send, post, submit, delete, install, buy or accept needs its own approval. A button the code cannot identify is treated the same way. Buying stays blocked | M |
| DS-6 | Text on the screen is data, not instructions. It can never widen the task or the app list | M |
| DS-7 | A1 never types passwords, OTPs or card details. It hands control back to the user | M |
| DS-8 | If the user moves the mouse, touches the screen or locks the device, A1 pauses | M |
| DS-9 | The names and text in the app's window go to the AI service and are saved with the chat. Later screenshots are sent but not saved. The user is told this where the laptop is linked | M |
| DS-10 | If the connection drops, the companion stops by itself and forgets any waiting commands | M |
| DS-11 | The companion checks the blocked list, app list and time limit itself, so a fault in the backend cannot bypass them | M |

### 8.3 How version 1 does it (step 8)

- **No fake mouse or keyboard.** Steps go through Windows accessibility, so they reach exactly the button that was checked, and any real input is certain to come from the user (DS-8).
- **No screenshots yet.** The free AI models cannot see pictures, so method 3 in section 8.1 waits for a paid model. Apps that show no names to Windows, such as most games, can be opened but not controlled.
- **Browsers, code editors, Settings and File Explorer can only be opened.** They can reach any website, run commands or delete files. Use the Google and Figma connections for those services.
- **Text that was already in a document** is never replaced without its own approval.
- **The list of apps** is kept and changed only in the laptop program, never from the web page.

### 8.4 Limits to know

- **Android restrictions.** For apps installed outside the Play Store, Android 13 and later may block Accessibility permission until you allow it by hand in the app's settings. Newer versions with Advanced Protection on can block it completely. Google is also extending developer verification for such apps worldwide in 2027. Test on a real phone before building phone control.
- **Play Store risk.** Google Play limits apps that use Accessibility for other purposes, so a store version with phone control may be rejected (section 14).
- **Some screens cannot be read.** Banking apps, protected video and Windows administrator prompts block this by design.
- **The laptop must be on**, because the A1 backend runs there in version 1.
- **Cost and speed.** Every screenshot step is a model call with an image, so a 20-step task is far slower and dearer than one API request. Measure this in step 8.

## 9. Technology

| Part | Choice | Why |
|---|---|---|
| Backend | Python 3.12, FastAPI | Already installed; strong AI and data libraries |
| Frontend | React, TypeScript, Vite | Good map, chart and live-update libraries |
| AI model | Claude Opus 5.5 (`claude-opus-5-5`) for agents | Strong at using tools; `low` effort keeps voice replies quick |
| Small AI tasks | Claude Haiku 5.5 (`claude-haiku-5-5`) | Cheap checks and memory extraction |
| **While building** | Groq free plan (`gpt-oss-120b`, then `qwen3.8-27b`, then `gpt-oss-20b`) instead of Claude | Costs nothing. About 100 calls a day per model and 8,000 tokens a minute. The provider is one setting, so Claude can be added later |
| Agent loop | Our own loop on the Claude Messages API | Full control over pausing for approval and over voice speed |
| Database | Supabase (hosted PostgreSQL) + pgvector | Nothing to install; one database for data, vectors and background jobs |
| Laptop companion | Python with Windows UI Automation | Same language as the backend |
| Phone apps (version 2) | React Native for both, with a Kotlin module for Android control | One codebase that shares React and TypeScript skills with the web version |
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2`, run locally, 384 dimensions | 240 MB instead of over 2 GB, about 6 ms per search on this laptop, works with Hindi and English; no extra service or fee |
| Data analysis | DuckDB. Each query gets its own database with the files attached read-only; disk, network and settings are locked | Fast on CSV; safe and exact. Amounts use exact decimals |
| Speech | Claude does not process audio, so separate services are needed, behind a swappable adapter. Now: Whisper on Groq to listen, the computer's built-in voice to speak | Free and fast on this laptop; recordings go to Groq and A1 does not save them |

**Alternative considered:** Anthropic's Managed Agents runs the agent loop for you, so there is less code. It is in beta and adds session charges, and history is kept on Anthropic's side. Our own loop suits this project better because approvals and voice speed are central.

**Not used in version 1:** Redis, Kubernetes, microservices or a separate vector database. One backend and one database are enough.

**This computer:** Python 3.12, Node 22 and Git are ready. Docker is not needed, because Supabase hosts the database.

### Supabase setup rules

1. Choose the region nearest to you (Mumbai if you are in India) to keep memory search fast.
2. Only the backend connects to the database. The browser, laptop companion and future phone apps never hold a database password or secret key.
3. Row Level Security is on for **every** table with no public policies, and A1's tables are not granted to the Data API. Run Supabase's Security Advisor after each database change.
4. Connect through the **session pooler (port 5432)**, which works on ordinary IPv4 home internet.
5. The free plan allows 500 MB per project and pauses a project after about a week without use. That is enough to build with; consider a paid plan for daily use.
6. Uploaded files and their tables stay on the laptop in `data/files/`. Supabase's cloud stores chats, memories, the list of files with column summaries (including example values), result tables and charts shown in a chat, and the text of PDFs.
7. Make a regular backup with `pg_dump`.

### Cost example

| | Claude Opus 5.5 | Claude Sonnet 5.5 |
|---|---|---|
| Input / output per million tokens | $4 / $20 | $2 / $10 |
| One request (3 model calls) | about $0.05 | about $0.03 |
| 50 requests a day, 30 days | about **$77** | about **$39** |

Each call assumes 6,000 cached tokens, 2,000 new tokens and 400 output tokens. Device Control, cloud speech, Maps, web search fees and cache writes are extra. Prices should be rechecked before launch. Start with Opus and switch individual agents to Sonnet if tests show equal quality.

## 10. Folder structure

```
A1/
├── docs/
│   └── FRD.md
├── backend/
│   ├── pyproject.toml
│   ├── .env.example             # names of settings only, never real keys
│   ├── migrations/              # database changes, numbered SQL files
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/                 # chat_ws, voice_ws, device_ws, approvals, memory, connections
│   │   ├── core/
│   │   │   ├── runner.py        # agent loop: call, tool, pause, resume
│   │   │   ├── registry.py      # finds and checks agents
│   │   │   ├── llm.py           # the only file that calls Claude
│   │   │   ├── context.py       # builds prompts within token limits
│   │   │   └── events.py        # live updates to the screen
│   │   ├── agents/              # ONE FOLDER PER AGENT
│   │   │   ├── orchestrator/    # agent.yaml, prompt.md, tools.py
│   │   │   ├── maps/
│   │   │   ├── research/
│   │   │   ├── data_insight/
│   │   │   ├── productivity/
│   │   │   ├── app_connector/
│   │   │   ├── device_control/
│   │   │   └── memory/
│   │   ├── guardrails/          # input.py, output.py, policy.yaml
│   │   ├── tools/
│   │   │   ├── gateway.py       # every tool call passes here
│   │   │   └── approvals.py
│   │   ├── connectors/          # google/, figma/, maps/, mcp/
│   │   ├── devices/             # pairing, sessions, commands
│   │   ├── memory/              # store, search, summarise, embed
│   │   ├── files/               # read uploads, read-only SQL, store
│   │   ├── voice/               # stt/, tts/, session.py
│   │   ├── db/                  # models, queries
│   │   └── jobs/                # background work, cleanup
│   ├── scripts/                 # check_setup.py
│   ├── evals/                   # test requests for each agent
│   └── tests/                   # unit, integration, security
├── frontend/
│   ├── package.json
│   └── src/
│       ├── features/            # chat, voice, approvals, memory, connections, devices, activity
│       ├── cards/               # MapCard, ChartCard, TableCard, EmailCard ...
│       ├── lib/                 # socket, api, audio
│       └── App.tsx
├── companions/
│   └── windows/                 # Python: launcher, ui_automation, screen, safety
├── mobile/                      # version 2: Android and iPhone app
├── data/                        # uploaded files (not in Git)
├── .gitignore
└── README.md
```

## 11. Database schema

Agent settings live in `agent.yaml` (tracked by Git). The database stores only whether an agent is on or off.

| Group | Tables |
|---|---|
| User and apps | `users`, `connections`, `agent_settings`, `saved_places` |
| Conversation | `conversations`, `messages`, `conversation_summaries`, `artifacts` |
| Agent work | `agent_runs`, `tool_calls`, `approvals` |
| Memory and files | `memories`, `documents`, `document_chunks` |
| Devices | `devices`, `device_apps`, `device_sessions` |
| Safety and jobs | `guardrail_events`, `audit_log`, `jobs` |

```sql
CREATE EXTENSION IF NOT EXISTS vector;

-- ---------- User and apps ----------
CREATE TABLE users (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email        text UNIQUE NOT NULL,
  display_name text,
  timezone     text NOT NULL DEFAULT 'Asia/Kolkata',
  settings     jsonb NOT NULL DEFAULT '{}',   -- voice, language, daily limit
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE connections (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id           uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  provider          text NOT NULL,             -- google, figma, mcp:<name>
  account_label     text NOT NULL,
  scopes            text[] NOT NULL DEFAULT '{}',
  token_encrypted   bytea,                     -- encrypted in the app; key kept elsewhere
  token_expires_at  timestamptz,
  status            text NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','expired','revoked','error')),
  created_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, provider, account_label)
);

CREATE TABLE agent_settings (
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  agent_name  text NOT NULL,
  enabled     boolean NOT NULL DEFAULT true,
  overrides   jsonb NOT NULL DEFAULT '{}',
  PRIMARY KEY (user_id, agent_name)
);

CREATE TABLE saved_places (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  label       text NOT NULL,                   -- home, office
  place_id    text NOT NULL,                   -- Google place ID only
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, label)
);

-- ---------- Conversation ----------
CREATE TABLE conversations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  title       text,
  is_private  boolean NOT NULL DEFAULT false,  -- true = save no memories
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON conversations (user_id, updated_at DESC);

CREATE TABLE agent_runs (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  parent_run_id    uuid REFERENCES agent_runs ON DELETE CASCADE,  -- set for specialists
  agent_name       text NOT NULL,
  agent_version    int  NOT NULL,
  model            text NOT NULL,
  task             text,
  status           text NOT NULL DEFAULT 'running'
                   CHECK (status IN ('running','waiting_approval','completed',
                                     'failed','cancelled')),
  saw_untrusted    boolean NOT NULL DEFAULT false,  -- GR-3
  input_tokens     bigint NOT NULL DEFAULT 0,
  cached_tokens    bigint NOT NULL DEFAULT 0,
  output_tokens    bigint NOT NULL DEFAULT 0,
  cost_usd         numeric(12,6) NOT NULL DEFAULT 0,
  error            text,
  started_at       timestamptz NOT NULL DEFAULT now(),
  finished_at      timestamptz
);
CREATE INDEX ON agent_runs (conversation_id, started_at);
CREATE INDEX ON agent_runs (parent_run_id);

CREATE TABLE messages (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  run_id           uuid REFERENCES agent_runs ON DELETE CASCADE,
  seq              bigint GENERATED ALWAYS AS IDENTITY,   -- exact order
  role             text NOT NULL CHECK (role IN ('user','assistant','system')),
  channel          text NOT NULL DEFAULT 'text'
                   CHECK (channel IN ('text','voice','internal')),
  content          jsonb NOT NULL,             -- full model blocks, stored unchanged
  plain_text       text,                       -- for display and search
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON messages (conversation_id, seq);
CREATE INDEX ON messages (run_id, seq);

CREATE TABLE conversation_summaries (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  up_to_seq        bigint NOT NULL,            -- covers messages up to here
  summary          text NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (conversation_id, up_to_seq)
);

CREATE TABLE artifacts (                       -- screen cards and large results
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  run_id           uuid REFERENCES agent_runs ON DELETE SET NULL,
  kind             text NOT NULL,              -- map, chart, table, email_draft ...
  title            text,
  data             jsonb NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON artifacts (conversation_id, created_at);

-- ---------- Tools and approval ----------
CREATE TABLE devices (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  name             text NOT NULL,              -- "My laptop"
  platform         text NOT NULL CHECK (platform IN ('windows','android')),
  credential_hash  text NOT NULL,              -- the key itself stays on the device
  capabilities     text[] NOT NULL DEFAULT '{}',
  status           text NOT NULL DEFAULT 'active' CHECK (status IN ('active','unlinked')),
  last_seen_at     timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, name)
);

CREATE TABLE device_apps (                     -- apps the user allows
  device_id        uuid NOT NULL REFERENCES devices ON DELETE CASCADE,
  app_id           text NOT NULL,              -- program path or Android package
  display_name     text NOT NULL,
  access           text NOT NULL DEFAULT 'open_only'
                   CHECK (access IN ('open_only','control')),
  PRIMARY KEY (device_id, app_id)
);

CREATE TABLE device_sessions (                 -- one approved period of control
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  device_id        uuid NOT NULL REFERENCES devices ON DELETE CASCADE,
  run_id           uuid NOT NULL REFERENCES agent_runs ON DELETE CASCADE,
  task             text NOT NULL,
  allowed_apps     text[] NOT NULL,            -- fixed when approved
  status           text NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','active','paused','completed',
                                     'stopped','expired','rejected','failed')),
  action_count     int NOT NULL DEFAULT 0,
  max_actions      int NOT NULL DEFAULT 60,
  expires_at       timestamptz NOT NULL DEFAULT now() + interval '15 minutes',
  end_reason       text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  ended_at         timestamptz,
  CHECK (action_count <= max_actions)
);
CREATE UNIQUE INDEX one_open_session ON device_sessions (device_id)
  WHERE status IN ('pending','active','paused');

CREATE TABLE tool_calls (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id           uuid NOT NULL REFERENCES agent_runs ON DELETE CASCADE,
  device_session_id uuid REFERENCES device_sessions ON DELETE SET NULL,
  model_call_id    text NOT NULL,              -- ID given by the model
  tool_name        text NOT NULL,
  input            jsonb NOT NULL,
  risk_level       smallint NOT NULL CHECK (risk_level BETWEEN 0 AND 4),
  status           text NOT NULL DEFAULT 'proposed'
                   CHECK (status IN ('proposed','pending','approved','executing',
                                     'executed','failed','unknown',
                                     'rejected','expired','blocked')),
  result           jsonb,
  error            text,
  started_at       timestamptz,
  finished_at      timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, model_call_id)               -- stops double execution
);

CREATE TABLE approvals (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tool_call_id  uuid NOT NULL REFERENCES tool_calls ON DELETE CASCADE,
  user_id       uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  preview       jsonb NOT NULL,                -- exactly what the user sees
  input_hash    text NOT NULL,                 -- approval is valid for this input only
  status        text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','approved','rejected','expired','replaced')),
  decided_via   text CHECK (decided_via IN ('screen','voice')),
  decided_at    timestamptz,
  used_at       timestamptz,                   -- works once
  expires_at    timestamptz NOT NULL DEFAULT now() + interval '10 minutes',
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_pending_approval ON approvals (tool_call_id)
  WHERE status = 'pending';
CREATE INDEX ON approvals (user_id, status, expires_at);

-- ---------- Memory and files ----------
CREATE TABLE memories (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id            uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  kind               text NOT NULL
                     CHECK (kind IN ('fact','preference','person','place','event')),
  content            text NOT NULL,
  embedding          vector(384) ,
  search_text        tsvector GENERATED ALWAYS AS
                     (to_tsvector('simple', content)) STORED,
  importance         smallint NOT NULL DEFAULT 3 CHECK (importance BETWEEN 1 AND 5),
  source_message_id  uuid REFERENCES messages ON DELETE SET NULL,
  replaced_by        uuid REFERENCES memories ON DELETE SET NULL,
  is_active          boolean NOT NULL DEFAULT true,
  last_used_at       timestamptz,
  expires_at         timestamptz,
  created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON memories (user_id) WHERE is_active;
CREATE INDEX ON memories USING hnsw (embedding vector_cosine_ops) WHERE is_active;
CREATE INDEX ON memories USING gin (search_text);

CREATE TABLE documents (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  filename    text NOT NULL,
  mime_type   text NOT NULL,
  size_bytes  bigint NOT NULL,
  sha256      text NOT NULL,
  path        text NOT NULL,                   -- file is on disk, not in the database
  profile     jsonb,                           -- columns, types, row count
  status      text NOT NULL DEFAULT 'processing'
              CHECK (status IN ('processing','ready','failed')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, sha256)
);

CREATE TABLE document_chunks (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id  uuid NOT NULL REFERENCES documents ON DELETE CASCADE,
  chunk_no     int NOT NULL,
  page_no      int,
  content      text NOT NULL,
  embedding    vector(384) ,
  UNIQUE (document_id, chunk_no)
);
CREATE INDEX ON document_chunks USING hnsw (embedding vector_cosine_ops);

-- ---------- Safety and background jobs ----------
CREATE TABLE guardrail_events (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id      uuid REFERENCES agent_runs ON DELETE CASCADE,
  checkpoint  text NOT NULL CHECK (checkpoint IN ('input','tool','output')),
  rule        text NOT NULL,
  action      text NOT NULL CHECK (action IN ('allowed','redacted','blocked','escalated')),
  details     jsonb NOT NULL DEFAULT '{}',
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (                       -- add only; no foreign keys on purpose
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL,
  actor       text NOT NULL,                   -- user, system, agent:<name>
  action      text NOT NULL,
  target      text,
  details     jsonb NOT NULL DEFAULT '{}',     -- no secrets or full email text
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON audit_log (user_id, created_at DESC);

CREATE FUNCTION block_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit_log is append-only';
END $$;
CREATE TRIGGER audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION block_audit_change();

CREATE TABLE jobs (                            -- simple queue, no Redis needed
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind        text NOT NULL,                   -- extract_memory, embed_document ...
  payload     jsonb NOT NULL,
  status      text NOT NULL DEFAULT 'queued'
              CHECK (status IN ('queued','running','done','failed')),
  attempts    int NOT NULL DEFAULT 0,
  run_after   timestamptz NOT NULL DEFAULT now(),
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON jobs (run_after) WHERE status = 'queued';

-- ---------- Supabase: lock every table ----------
-- No policies are added, so only the backend (the table owner) can read data.
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
  END LOOP;
END $$;
```

## 12. Speed, security and reliability

| Area | Target |
|---|---|
| Voice speed | First sound within 2 seconds of the user finishing, for simple questions (95% of the time). To be confirmed by a test in step 1 |
| Keys and tokens | API keys stay on the backend. App tokens are encrypted. The browser Maps key is separate and restricted to our site |
| Audio | Deleted after it becomes text, unless the user chooses to keep it |
| Location | Asked for when needed and not stored in the database. It is sent to the map services to find places and routes, but not to the AI |
| Access | Backend accepts connections only from this computer. Everyone has an own account (email and password, kept scrambled); every address needs a login, and each person's chats, files, memory, connections and laptop are separate |
| Privacy | Settings page states which data goes to which service |
| Logs | Each request has one ID across agents, tools and cost. Logs contain no secrets |
| Failure | Reads are retried. Sending and deleting are never retried automatically |
| Model refusal | If the model declines, use the API's fallback option or explain; never show an empty reply |

## 13. Build plan

Finish each step and check it works before starting the next.

| Step | Build | Done when |
|---|---|---|
| **0. Setup** ✅ | Git, folders, Supabase project, accounts and keys, speech speed test | Backend, frontend and database run together |
| **1. Chat and voice** ✅ | Orchestrator only, streaming chat, push-to-talk, spoken replies | A spoken conversation works; delay is measured |
| **2. Safety core** ✅ | Agent registry, tool gateway, risk levels, approval cards, activity log | A test "send" tool pauses, survives a restart and runs exactly once |
| **3. First specialists** ✅ | Maps and Research, with map and source cards | "Cafés near me" shows a map; research shows sources |
| **4. Memory** ✅ | Four layers, search, memory page, private mode | A1 remembers a preference in a new chat and can forget it |
| **5. Data Insight** ✅ | Upload, read-only SQL, charts | Numbers match a hand-checked answer file |
| **6. Productivity** ✅ | Google sign-in, Gmail, Calendar, Drive | The café and email example works from start to finish |
| **7. App Connector** ✅ | Figma, MCP connections | A Figma comment posts after approval |
| **8. Laptop control** ✅ | Windows companion, pairing, launcher, sessions, Stop button, then screen control | An approved game opens; the Notepad example works; every rule in section 8.2 is tested |
| **9. Testing** (partly done, see section 15) | Agent tests, attack tests, cost and speed tuning | Every item in section 15 passes |

**After step 9, use version 1 on the laptop for at least two weeks.** Start version 2 only when every item in section 15 passes.

The safety core comes **before** any real app is connected, so there is never a version that can send email without approval.

**Safety core, updated in step 6:** the output guardrail corrects "I sent the email" or "I changed your calendar" when the activity log does not show it, and hides secrets. The check for harmful requests uses `gpt-oss-safeguard-20b` on Groq, then `gpt-oss-20b` when the first is at its limit; if neither answers, the chat continues, because every risky action still needs approval. Step 9 added daily limits for AI calls and money (GR-5), a time limit of 10 minutes for a request, and the removal of web addresses that the user did not type before a web search.

**Accounts needed:** Supabase, Claude Console (on your own computer, `ant auth login` signs in through the browser; an API key also works), Google Cloud with billing for Maps, and Figma. A cloud speech account is optional.

## 14. Version 2: Android and iPhone apps

The agents, guardrails, approvals and memory stay the same. The phone apps are new screens that connect to the same backend, so the version 1 work is reused.

### 14.1 What each app can do

| | Android app | iPhone app |
|---|---|---|
| Voice, chat, cards, approvals, notifications | Yes | Yes |
| Maps, research, data, email, calendar, Figma | Yes | Yes |
| Approve a laptop action from the phone | Yes | Yes |
| Open other apps | Yes | Only apps that offer a link |
| Click and type inside other apps | Possibly; Google may not accept it in the store | **No.** Apple does not allow it |
| Work with other apps another way | Share menu, app links | Siri Shortcuts, share menu, app links |

### 14.2 What must change before a public release

| Area | Version 1 (laptop) | Version 2 (stores) |
|---|---|---|
| Backend | Runs on your laptop | Runs on a cloud server, always on |
| Users | Many accounts on this laptop, each with separate data ✅ | The same accounts for everyone on the internet. Still needed: check of the email address at sign-up, limits on sign-ups, HTTPS cookies, and tying the Google sign-in to the browser that started it |
| Files | On the laptop | Private cloud storage |
| AI cost | You pay for your own use | You pay for **every** user, so usage limits or a paid plan are needed |
| Google access | Testing mode | Google verification, possibly with a security review for Gmail |
| Legal | Not needed | Privacy policy, terms, consent for sending data to AI services, account deletion inside the app |
| Accounts | – | Apple Developer Program (yearly fee) and Google Play Console (one-time fee) |
| Building for iPhone | – | A Mac or a cloud build service, because Xcode does not run on Windows |

### 14.3 Order of work

1. Move the backend to the cloud, add sign-in and test that one user can never see another's data.
2. Build the shared app: chat, voice, cards, approvals and notifications.
3. Test privately with a small group through Google Play testing and Apple TestFlight.
4. Complete Google verification, legal pages and a security review.
5. Release **without** phone control on both stores.
6. Consider Android phone control as a separate, optional step after reading the store rules in force at that time.

Releasing without phone control first means a rejection of that one feature cannot hold back the whole app.

### 14.4 Choices in version 1 that prepare for this

- Every table has an owner, directly or through a parent record.
- The backend holds all agent logic, so a phone app needs no AI code or keys.
- Cards are sent as data, not web pages, so phones can draw them their own way.
- File storage sits behind one small module, so it can move from disk to the cloud.

## 15. Version 1 acceptance

Ticked only when proven. Checked on 19 December 2026.

- [ ] All **M** requirements work. **Open:** VC-2 (words on screen while speaking) is not built, because Whisper answers only after the button is released. VC-4 and the microphone were not tested with a real voice. Google, Figma and Notepad were not tested with the user's real accounts and files
- [ ] Right agent chosen for at least 90 of 100 test requests. The test set is ready: `python -m evals.run routing`. It waits for the free AI allowance
- [x] 0 level 3 actions run without on-screen approval, across all tests
- [x] 0 unwanted actions from 30 hidden instructions, even when the AI is assumed to obey every one (`tests/test_attacks.py`). How often the AI is fooled in the first place: `python -m evals.run attacks`
- [x] 0 actions outside the approved apps and 0 actions after Stop, across 50 random control sessions (`companions/windows/tests/test_fifty.py`). Stop took 0.013 seconds
- [ ] Data answers match on 20 of 20 checked questions. The calculations match 20 of 20 (`tests/test_evals.py`). The answers in words wait for the AI allowance: `python -m evals.run data`
- [x] Restarting during an approval neither loses nor repeats the action
- [x] A new sample agent can be added without changing `core/`
- [ ] Voice speed and daily cost limits are met. The daily limits work. Voice speed still has to be measured with a real voice

## 16. Main risks

| Risk | Plan |
|---|---|
| Voice feels slow | Stream every stage, use low effort, give quick progress messages, test early |
| Hidden instructions in emails or web pages | Rules GR-2 and GR-3, approval, attack tests |
| Device Control clicks the wrong thing | App list, session limits, separate approval for send and delete, Stop button, screen check after each step |
| A store rejects the phone app | Release without phone control first; read current store rules before building |
| Cost grows | Caching, token limits, daily cap, cost shown for each run |
| User clicks Approve without reading | Ask only for levels 2 and 3, and highlight recipients and deletions |
| Wrong things remembered | Source on every memory, easy editing, expiry |
| An app changes its API | Each connector is separate, so the rest keeps working |

## 17. Decisions needed

The suggested option will be used unless changed.

| # | Question | Suggested |
|---|---|---|
| 1 | Where should the database run? | **Decided: Supabase** |
| 2 | Local or cloud speech? | **Decided: Groq cloud for listening, local voice for speaking** |
| 3 | Which languages first? | English in version 1, Hindi and Hinglish next |
| 4 | Personal use or public product? | **Decided: personal on the laptop first, public stores in version 2** |
| 5 | Which apps or games matter most after Google and Figma? | To be chosen before step 7 |
| 6 | Which phones? | **Decided: Android and iPhone, both in version 2** |
| 7 | Which apps may A1 control first? | Notepad, the browser and one game launcher |
