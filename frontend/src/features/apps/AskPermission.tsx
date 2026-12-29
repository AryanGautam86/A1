import { useEffect, useState } from 'react'
import { getPermission, setPermission } from '../../lib/api'

/** Asked once on the computer where A1 runs: may A1 handle the browser's tabs and windows? */
export default function AskPermission() {
  const [asking, setAsking] = useState(false)
  useEffect(() => {
    let current = true
    getPermission().then(
      (found) => current && setAsking(found.here && found.computer_control === null),
      () => {},
    )
    return () => {
      current = false
    }
  }, [])
  if (!asking) return null
  const answer = (yes: boolean) => {
    setAsking(false)
    void setPermission(yes).catch(() => {})
  }
  return (
    <div className="ask-permission" role="dialog" aria-label="Permission">
      <p>
        <strong>May A1 handle your browser and Windows settings?</strong>
        <span>When you ask, A1 can switch, open, close and resize browser tabs and windows, and turn Bluetooth, Wi-Fi, airplane mode and dark mode on or off, or connect a Bluetooth device. It never closes its own tab. You can change this in Privacy and security.</span>
      </p>
      <div>
        <button type="button" className="primary" data-track="permission:allow" onClick={() => answer(true)}>Allow</button>
        <button type="button" data-track="permission:deny" onClick={() => answer(false)}>Not now</button>
      </div>
    </div>
  )
}
