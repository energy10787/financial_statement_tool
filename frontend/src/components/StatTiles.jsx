// Each tile has a label, a value, and optionally a note and a tone ("good" or "bad").
export default function StatTiles({ tiles }) {
  return (
    <dl className="tiles">
      {tiles.map(({ label, value, note, tone }) => (
        <div className="card tile" key={label}>
          <dt>{label}</dt>
          <dd className={tone}>{value}</dd>
          {note && <dd className="note">{note}</dd>}
        </div>
      ))}
    </dl>
  )
}
