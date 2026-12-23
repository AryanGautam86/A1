import { useId } from 'react'

/** The bars inside the A are a voice. In voice mode they show what A1 is doing.
 * `colored`: the letters are filled with a gradient, as in voice mode. */
export default function Logo({ state, colored }: { state?: string; colored?: boolean }) {
  const id = useId()
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches
  return (
    <svg className={`logo ${state ?? ''} ${colored ? 'colored' : ''}`} viewBox="0 0 108 82" role="img" aria-label="A1">
      {colored && (
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="108" y2="82" gradientUnits="userSpaceOnUse">
            <stop offset="0.05" stopColor="#ef2b2b" />
            <stop offset="0.5" stopColor="#0b0b0b" />
            <stop offset="0.95" stopColor="#22c55e" />
            {/* While A1 listens, the colours turn around the letters. */}
            {state === 'hearing' && !still && (
              <animateTransform
                attributeName="gradientTransform" type="rotate"
                from="0 54 41" to="360 54 41" dur="2.5s" repeatCount="indefinite"
              />
            )}
          </linearGradient>
        </defs>
      )}
      {/* A light edge, so that the black part keeps its shape on a dark page. */}
      {colored && <path className="edge" d="M10 72 36 10l26 62M80 24l18-14v62" />}
      <path className="letters" d="M10 72 36 10l26 62M80 24l18-14v62" style={colored ? { stroke: `url(#${id})` } : undefined} />
      {colored && (
        <g className="voice-edge">
          <path d="M28 52v11" />
          <path d="M36 47v21" />
          <path d="M44 52v11" />
        </g>
      )}
      <g className="voice">
        <path d="M28 52v11" />
        <path d="M36 47v21" />
        <path d="M44 52v11" />
      </g>
    </svg>
  )
}
