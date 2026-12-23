export type LinkData = { url: string }

/** For a website that the browser did not let A1 open by itself. */
export default function LinkCard({ data }: { data: LinkData }) {
  const site = new URL(data.url).hostname.replace(/^www\./, '')
  return (
    <>
      <a className="button primary" href={data.url} target="_blank" rel="noopener noreferrer">Open {site}</a>
      <p className="hint">To open websites by themselves next time, allow pop-ups for A1: click the blocked pop-up sign in the address bar.</p>
    </>
  )
}
