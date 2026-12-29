import { useEffect, useMemo, useState } from 'react'
import { getApps, openApp, type AppList } from '../../lib/api'
import { go } from '../../lib/route'
import AccountCorner from '../account/AccountCorner'

type Site = { name: string; url: string; group: string }

// Websites people use most, in groups. They open in a new tab of this browser.
const SITE_GROUPS: [string, [string, string][]][] = [
  ['Search engines', [
    ['Google', 'https://www.google.com'], ['Bing', 'https://www.bing.com'], ['DuckDuckGo', 'https://duckduckgo.com'],
    ['Yahoo', 'https://www.yahoo.com'],
  ]],
  ['AI tools', [
    ['ChatGPT', 'https://chatgpt.com'], ['Claude', 'https://claude.ai'], ['Gemini', 'https://gemini.google.com'],
    ['Perplexity', 'https://www.perplexity.ai'], ['Copilot', 'https://copilot.microsoft.com'],
  ]],
  ['Social media', [
    ['Instagram', 'https://www.instagram.com'], ['Facebook', 'https://www.facebook.com'], ['X', 'https://x.com'],
    ['Snapchat', 'https://web.snapchat.com'], ['Reddit', 'https://www.reddit.com'], ['Pinterest', 'https://www.pinterest.com'],
    ['Threads', 'https://www.threads.net'], ['LinkedIn', 'https://www.linkedin.com'],
  ]],
  ['Chat and calls', [
    ['WhatsApp Web', 'https://web.whatsapp.com'], ['Telegram', 'https://web.telegram.org'],
    ['Discord', 'https://discord.com/app'], ['Google Meet', 'https://meet.google.com'], ['Zoom', 'https://zoom.us'],
  ]],
  ['Email', [
    ['Gmail', 'https://mail.google.com'], ['Outlook', 'https://outlook.live.com'], ['Yahoo Mail', 'https://mail.yahoo.com'],
    ['Proton Mail', 'https://mail.proton.me'], ['Zoho Mail', 'https://mail.zoho.in'], ['iCloud Mail', 'https://www.icloud.com/mail'],
    ['Rediffmail', 'https://mail.rediff.com'],
  ]],
  ['Movies and TV', [
    ['YouTube', 'https://www.youtube.com'], ['JioHotstar', 'https://www.hotstar.com'], ['Netflix', 'https://www.netflix.com'],
    ['Prime Video', 'https://www.primevideo.com'], ['SonyLIV', 'https://www.sonyliv.com'], ['ZEE5', 'https://www.zee5.com'],
    ['MX Player', 'https://www.mxplayer.in'], ['Twitch', 'https://www.twitch.tv'],
  ]],
  ['Music', [
    ['Spotify', 'https://open.spotify.com'], ['JioSaavn', 'https://www.jiosaavn.com'], ['YouTube Music', 'https://music.youtube.com'],
    ['Gaana', 'https://gaana.com'], ['Apple Music', 'https://music.apple.com'],
  ]],
  ['Food delivery', [
    ["Domino's", 'https://www.dominos.co.in'], ['Zomato', 'https://www.zomato.com'], ['Swiggy', 'https://www.swiggy.com'],
    ['Pizza Hut', 'https://www.pizzahut.co.in'], ["McDonald's", 'https://www.mcdelivery.co.in'], ['KFC', 'https://online.kfc.co.in'],
    ['Blinkit', 'https://blinkit.com'], ['Zepto', 'https://www.zeptonow.com'], ['BigBasket', 'https://www.bigbasket.com'],
  ]],
  ['Shopping', [
    ['Amazon', 'https://www.amazon.in'], ['Flipkart', 'https://www.flipkart.com'], ['Myntra', 'https://www.myntra.com'],
    ['Meesho', 'https://www.meesho.com'], ['Ajio', 'https://www.ajio.com'], ['Nykaa', 'https://www.nykaa.com'],
  ]],
  ['Travel', [
    ['Google Maps', 'https://maps.google.com'], ['IRCTC', 'https://www.irctc.co.in'], ['MakeMyTrip', 'https://www.makemytrip.com'],
    ['Uber', 'https://m.uber.com'], ['Ola', 'https://book.olacabs.com'], ['redBus', 'https://www.redbus.in'],
    ['Booking.com', 'https://www.booking.com'],
  ]],
  ['Payments and money', [
    ['Paytm', 'https://paytm.com'], ['PhonePe', 'https://www.phonepe.com'], ['Google Pay', 'https://pay.google.com'],
    ['Groww', 'https://groww.in'], ['Zerodha', 'https://kite.zerodha.com'],
  ]],
  ['Gaming', [
    ['Chess.com', 'https://www.chess.com'], ['Lichess', 'https://lichess.org'], ['Steam', 'https://store.steampowered.com'],
    ['Epic Games', 'https://store.epicgames.com'], ['Poki', 'https://poki.com'], ['Xbox', 'https://www.xbox.com'],
  ]],
  ['News and sports', [
    ['Google News', 'https://news.google.com'], ['Times of India', 'https://timesofindia.indiatimes.com'],
    ['NDTV', 'https://www.ndtv.com'], ['BBC', 'https://www.bbc.com'], ['Cricbuzz', 'https://www.cricbuzz.com'],
    ['ESPNcricinfo', 'https://www.espncricinfo.com'],
  ]],
  ['Work and study', [
    ['Google Drive', 'https://drive.google.com'],
    ['Google Docs', 'https://docs.google.com'], ['Microsoft 365', 'https://www.office.com'], ['Canva', 'https://www.canva.com'],
    ['Notion', 'https://www.notion.so'], ['GitHub', 'https://github.com'], ['Wikipedia', 'https://www.wikipedia.org'],
    ['Google Translate', 'https://translate.google.com'], ['Coursera', 'https://www.coursera.org'],
    ['Khan Academy', 'https://www.khanacademy.org'],
  ]],
]
const SITES: Site[] = SITE_GROUPS.flatMap(([group, sites]) => sites.map(([name, url]) => ({ name, url, group })))

// The apps of the user's computer, in groups by their names. The first group that matches.
const APP_GROUPS: [string, RegExp][] = [
  ['Browsers', /\b(chrome|chromium|edge|firefox|brave|opera|vivaldi|browser|tor)\b/i],
  ['Email', /outlook|\bmail\b|gmail|thunderbird|mailbird|em client|proton/i],
  ['Social and chat', /whatsapp|telegram|discord|instagram|facebook|messenger|snapchat|signal|skype|teams|zoom|slack|phone link|linkedin|\bx\b/i],
  ['Movies, music and photos', /netflix|prime video|hotstar|spotify|vlc|media player|films|movies|music|photos|camera|clipchamp|itunes|youtube|sound recorder|kodi|obs/i],
  ['Gaming', /xbox|steam|epic games|game|minecraft|roblox|valorant|riot|ubisoft|\bea\b|battle\.net|gog|solitaire|chess/i],
  ['Office and work', /\bword\b|excel|powerpoint|onenote|office|acrobat|pdf|calendar|to do|notepad|sticky notes|whiteboard|onedrive|dropbox|drive|notion|evernote|canva|paint|snipping|calculator|clock|xps/i],
  ['Developer tools', /visual studio|code|python|idle|pycharm|node|git|docker|java|android studio|intellij|mingw|sdk|terminal|powershell|postman|application verifier|gpuview|performance (analyzer|recorder)|app cert kit/i],
  ['System and settings', /settings|control panel|task manager|file explorer|disk|defragment|recovery|backup|diagnostic|system|resource monitor|odbc|iscsi|magnifier|narrator|keyboard|voice access|live captions|character map|remote|quick assist|steps recorder|store|update|driver|hp|intel|security|feedback|get help|get started|7-zip|winrar|ultraviewer|wireless display/i],
]

function appGroup(name: string) {
  return APP_GROUPS.find(([, words]) => words.test(name))?.[0] ?? 'Other apps'
}

function grouped<T>(items: T[], groupOf: (item: T) => string, order: string[]) {
  const groups = new Map<string, T[]>(order.map((group) => [group, []]))
  for (const item of items) {
    const group = groupOf(item)
    groups.set(group, [...(groups.get(group) ?? []), item])
  }
  return [...groups].filter(([, members]) => members.length > 0)
}

const host = (url: string) => new URL(url).hostname

/** The site's own small picture. Only the site's name is sent, nothing about the user. */
const favicon = (url: string) => `https://www.google.com/s2/favicons?domain=${host(url)}&sz=64`

function letterColor(name: string) {
  let hash = 0
  for (const letter of name) hash = (hash * 31 + letter.charCodeAt(0)) % 360
  return `hsl(${hash} 55% 42%)`
}

type Props = { onLogOut: () => Promise<void> }

/** Apps mode: every app of the computer and the websites people use, opened with one click. */
export default function AppsMode({ onLogOut }: Props) {
  const [list, setList] = useState<AppList | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [said, setSaid] = useState<string | null>(null)
  const [opening, setOpening] = useState<string | null>(null)

  useEffect(() => {
    let current = true
    getApps().then(
      (found) => current && setList(found),
      (error: Error) => current && setProblem(error.message),
    )
    return () => {
      current = false
    }
  }, [])

  const [only, setOnly] = useState<string | null>(null)
  const words = search.trim().toLowerCase()
  // A search finds a name or a whole group, such as "gaming".
  const fits = (name: string, group: string) =>
    (only === null || only === group) && (name.toLowerCase().includes(words) || group.toLowerCase().includes(words))
  const siteGroups = grouped(
    SITES.filter((site) => fits(site.name, site.group)), (site) => site.group, SITE_GROUPS.map(([group]) => group),
  )
  const appGroups = useMemo(
    () => grouped(
      (list?.apps ?? []).filter((app) => fits(app, appGroup(app))), appGroup,
      [...APP_GROUPS.map(([group]) => group), 'Other apps'],
    ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [list, words, only],
  )
  const allGroups = [
    ...SITE_GROUPS.map(([group]) => group),
    ...grouped(list?.apps ?? [], appGroup, [...APP_GROUPS.map(([group]) => group), 'Other apps']).map(([group]) => group),
  ]

  async function launch(name: string) {
    setOpening(name)
    setSaid(null)
    try {
      setSaid((await openApp(name)).text)
    } catch (error) {
      setSaid((error as Error).message)
    } finally {
      setOpening(null)
    }
  }

  function visit(site: Site) {
    window.open(site.url, '_blank', 'noopener')
    setSaid(`${site.name} was opened in a new tab.`)
  }

  const where = list?.where
  return (
    <div className="apps-mode">
      <header className="apps-top">
        <button type="button" className="back" data-track="apps:back" onClick={() => go('#/home')}>
          ← Back
        </button>
        <h1>Apps mode</h1>
        <input
          type="search" className="apps-search" placeholder="Search apps and websites"
          aria-label="Search apps and websites" value={search} onChange={(event) => setSearch(event.target.value)}
        />
      </header>
      <div className="apps-groups" role="group" aria-label="Show one group">
        <button type="button" aria-pressed={only === null} onClick={() => setOnly(null)}>All</button>
        {allGroups.map((group) => (
          <button key={group} type="button" aria-pressed={only === group} onClick={() => setOnly(only === group ? null : group)}>
            {group}
          </button>
        ))}
      </div>
      {said && <p className="apps-said" role="status">{said}</p>}

      <section aria-labelledby="sites-title">
        <h2 id="sites-title">Websites</h2>
        {siteGroups.map(([group, members]) => (
          <div key={group} className="app-group">
            <h3>{group}</h3>
            <div className="app-grid">
              {members.map((site) => (
                <button key={site.name} type="button" className="app-tile" data-track="apps:site" onClick={() => visit(site)}>
                  <img src={favicon(site.url)} alt="" width={32} height={32} loading="lazy" />
                  <span>{site.name}</span>
                </button>
              ))}
            </div>
          </div>
        ))}
        {siteGroups.length === 0 && <p className="apps-note">No website matches.</p>}
      </section>

      <section aria-labelledby="apps-title">
        <h2 id="apps-title">
          Apps{list?.name && where !== 'none' ? <small> on {list.name}</small> : null}
        </h2>
        {problem && <p className="apps-note">{problem}</p>}
        {!list && !problem && <p className="apps-note">Finding the apps…</p>}
        {where === 'none' && (
          <p className="apps-note">
            Apps open on your laptop. Download the A1 laptop program and link it under{' '}
            <button type="button" className="link" onClick={() => go('#/connections')}>Connections</button>.
          </p>
        )}
        {where === 'offline' && (
          <p className="apps-note">{list?.name ?? 'Your laptop'} is not connected. Start the A1 laptop program on it.</p>
        )}
        {(where === 'here' || where === 'laptop' || where === 'offline') && (
          appGroups.map(([group, members]) => (
          <div key={group} className="app-group">
            <h3>{group}</h3>
            <div className="app-grid">
            {members.map((app) => (
              <button
                key={app} type="button" className="app-tile" data-track="apps:app"
                disabled={where === 'offline' || opening !== null} onClick={() => void launch(app)}
              >
                <span className="app-letter" style={{ background: letterColor(app) }} aria-hidden="true">
                  {app.trim().charAt(0).toUpperCase()}
                </span>
                <span>{opening === app ? 'Opening…' : app}</span>
              </button>
            ))}
            </div>
          </div>
          ))
        )}
        {list && list.apps.length > 0 && appGroups.length === 0 && <p className="apps-note">No app matches.</p>}
      </section>
      <AccountCorner onLogOut={onLogOut} />
    </div>
  )
}
