import { useId, useRef } from 'react'
import type { ReactNode } from 'react'
import { Icon } from './ui'

export function EvidenceDrawer({ label, close, source, children }: {
  label: string; close: string; source: string; children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  return <><button type="button" className="evidence-trigger" aria-haspopup="dialog" onClick={() => ref.current?.showModal()}>
    <Icon name="source"/>{label}<Icon name="left"/></button>
    <dialog className="evidence-drawer" aria-labelledby={id} ref={ref}>
      <header><h2 id={id}>{label}</h2><button type="button" className="button secondary" onClick={() => ref.current?.close()}>{close}</button></header>
      <p className="data-note">{source}</p>{children}
    </dialog></>
}
