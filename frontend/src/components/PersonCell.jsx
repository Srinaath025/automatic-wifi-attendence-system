/**
 * Purpose: Reusable React UI component for PersonCell.
 */

import { Smartphone, UserRound } from 'lucide-react'
import { initials } from '../services/format'

export default function PersonCell({ name, caption, icon = false }) {
  const Icon = icon ? Smartphone : UserRound
  return (
    <div className="person-cell">
      <span className="person-avatar">{icon ? <Icon size={15} /> : initials(name)}</span>
      <span>
        <strong>{name || '—'}</strong>
        {caption && <small>{caption}</small>}
      </span>
    </div>
  )
}
