import type { Me } from '../../lib/me'

/** Your picture, or the first letters of your name. */
export default function Avatar({ me, size }: { me: Pick<Me, 'name' | 'picture' | 'pictureVersion'>; size?: 'large' }) {
  const initials = me.name.split(/\s+/).map((word) => [...word][0]).slice(0, 2).join('').toUpperCase()
  return (
    <i className={`avatar ${size ?? ''}`} aria-hidden="true">
      {me.picture ? <img src={`/api/profile/picture?v=${me.pictureVersion}`} alt="" /> : initials}
    </i>
  )
}
