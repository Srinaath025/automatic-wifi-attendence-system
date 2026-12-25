/**
 * Purpose: Reusable React UI component for PanelHeader.
 */

export default function PanelHeader({ title, caption, action }) {
  return (
    <div className="panel-header">
      <div>
        <h2>{title}</h2>
        {caption && <p>{caption}</p>}
      </div>
      {action}
    </div>
  )
}
