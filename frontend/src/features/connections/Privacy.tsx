const ROWS = [
  ['What you type, and what A1 needs to answer it', 'Groq (the AI service)'],
  ['Your voice recording', 'Groq, to turn it into text. A1 does not keep it'],
  ['Voice mode, before you say “A1”', 'This laptop only. It is not kept'],
  ['Voice mode, what you say after “A1”', 'Groq, to turn it into text. A1 does not keep it'],
  ['Your A1 password', 'Your Supabase database, scrambled. Nobody can read it back'],
  ['Chats, memories, text of PDFs, results and cards', 'Your Supabase database'],
  ['Original files and their tables, Figma copies', 'This laptop only'],
  ['Google and Figma sign-ins', 'Supabase, encrypted. The key is on this laptop'],
  ['Places you search, and your position if you allow it', 'OpenStreetMap services. Your position is not saved'],
  ['Names of things you ask to see', 'Wikipedia, which also sends the photo to your browser'],
  ['Web searches', 'Groq, which searches the web'],
  ['Names and text in an app that A1 controls', 'Groq and Supabase. No pictures of your screen'],
]

export default function Privacy() {
  return (
    <details>
      <summary>Where your data goes</summary>
      <div className="table">
        <table>
          <thead>
            <tr><th scope="col">What</th><th scope="col">Where</th></tr>
          </thead>
          <tbody>
            {ROWS.map(([what, where]) => (
              <tr key={what}><td>{what}</td><td>{where}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
