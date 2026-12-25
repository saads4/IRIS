import type { ReactNode } from 'react'

/** A labelled form control. The label wraps the control, so clicking it focuses the control. */
export default function ConfigField({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>
}
