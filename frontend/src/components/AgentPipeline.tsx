import { AGENT_NAMES, useIRISStore } from '../store/irisStore'

/** One line showing what each agent is doing. */
export default function AgentPipeline() {
  const agentStatuses = useIRISStore((s) => s.agentStatuses)
  return (
    <div className="panel agents" role="status">
      {AGENT_NAMES.map((name) => {
        const { status, message } = agentStatuses[name]
        return <span key={name} className={`agent ${status}`}>{name} <span className="label">{message}</span></span>
      })}
    </div>
  )
}
