import { EXPERT_OPTIONS, useIRISStore } from '../store/irisStore'
import type { ExpertType } from '../store/irisStore'
import ConfigField from './ConfigField'

type NumberKey = 'capital' | 'commissionBps' | 'slippageBps' | 'maxPositionPct' | 'mcPaths'

/** The inputs shared by the Strategy Lab form and the saved defaults in Settings. */
export function NumberField({ label, name, min, max, step = 1, disabled }: {
  label: string; name: NumberKey; min: number; max?: number; step?: number; disabled?: boolean
}) {
  const value = useIRISStore((s) => s[name])
  const setInput = useIRISStore((s) => s.setInput)
  return (
    <ConfigField label={label}>
      <input className="input" type="number" value={value || ''} min={min} max={max} step={step}
        placeholder="0" disabled={disabled} onChange={(e) => setInput(name, Number(e.target.value))} />
    </ConfigField>
  )
}

export function AssetField({ label, disabled }: { label: string; disabled?: boolean }) {
  const asset = useIRISStore((s) => s.asset)
  const provider = useIRISStore((s) => s.dataProvider)
  const setInput = useIRISStore((s) => s.setInput)
  return (
    <ConfigField label={label}>
      <input className="input" type="text" value={asset} disabled={disabled}
        placeholder={provider === 'angelone' ? 'RELIANCE' : 'AAPL'}
        onChange={(e) => setInput('asset', e.target.value.toUpperCase())} />
    </ConfigField>
  )
}

export function CapitalField({ disabled }: { disabled?: boolean }) {
  const indian = useIRISStore((s) => s.dataProvider === 'angelone')
  return <NumberField label={indian ? 'Capital (₹)' : 'Capital'} name="capital" min={1000} step={1000} disabled={disabled} />
}

export function ExpertField({ label, disabled }: { label: string; disabled?: boolean }) {
  const expertType = useIRISStore((s) => s.expertType)
  const setInput = useIRISStore((s) => s.setInput)
  return (
    <ConfigField label={label}>
      <select className="input" value={expertType} disabled={disabled}
        onChange={(e) => setInput('expertType', e.target.value as ExpertType)}>
        {EXPERT_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </ConfigField>
  )
}
