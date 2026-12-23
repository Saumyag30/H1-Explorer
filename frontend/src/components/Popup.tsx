import { createPortal } from "react-dom";
import { useEffect, useRef, type ReactNode } from "react";
import { Icon } from "./Icon";

/** Centred pop-up over the sky. Escape or a click outside closes it. */
export function Popup({ title, onClose, children, width = 760, footer }: { title: string; onClose: () => void; children: ReactNode; width?: number; footer?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const close = useRef(onClose); close.current = onClose;
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") close.current(); };
    window.addEventListener("keydown", key);
    return () => { window.removeEventListener("keydown", key); before?.focus?.(); };
  }, []);
  return createPortal(   // a panel with backdrop-filter would otherwise become the frame of a fixed child
    <div className="scrim" onPointerDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="popup glass" role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref} style={{ width }}>
        <header><h2>{title}</h2><button className="icon" onClick={onClose} aria-label="Close"><Icon name="close" /></button></header>
        <div className="popup-body">{children}</div>
        {footer && <footer>{footer}</footer>}
      </div>
    </div>, document.body);
}
