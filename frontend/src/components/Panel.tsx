import type { ReactNode } from 'react'

export default function Panel({ title, extra, flush = false, children }: {
  title: string
  extra?: ReactNode
  /** Let tables run to the panel's edges */
  flush?: boolean
  children: ReactNode
}) {
  return (
    <section className="panel">
      <h2 className="panel-title">{title}{extra}</h2>
      {flush ? children : <div className="panel-body">{children}</div>}
    </section>
  )
}
