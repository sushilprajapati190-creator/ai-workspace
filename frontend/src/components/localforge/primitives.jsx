import React from "react";

export function cx(...a) { return a.filter(Boolean).join(" "); }

const SEV = {
  online: "#10B981", building: "#F59E0B", offline: "#EF4444",
  emerald: "#10B981", amber: "#F59E0B", rose: "#EF4444",
  indigo: "#6366F1", cyan: "#06B6D4", violet: "#8B5CF6", slate: "#6B7280",
};

export function StatusDot({ color = "slate", pulse }) {
  return (
    <span
      className={cx("inline-block w-2 h-2 rounded-full shrink-0", pulse && "lf-pulse")}
      style={{ background: SEV[color] || color, boxShadow: `0 0 8px ${SEV[color] || color}` }}
    />
  );
}

export function Badge({ children, color = "slate", className, ...rest }) {
  const c = SEV[color] || color;
  return (
    <span
      className={cx("inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-[11px] font-medium lf-mono", className)}
      style={{ color: c, background: `${c}1f`, border: `1px solid ${c}33` }}
      {...rest}
    >
      {children}
    </span>
  );
}

export function Panel({ children, className, ...rest }) {
  return (
    <div className={cx("rounded-lg border", className)}
         style={{ background: "var(--lf-card)", borderColor: "var(--lf-border)" }} {...rest}>
      {children}
    </div>
  );
}

export function Overline({ children, className }) {
  return <div className={cx("text-[11px] font-medium uppercase tracking-wider", className)}
              style={{ color: "#6B7280" }}>{children}</div>;
}

export function IconBtn({ icon: Icon, active, onClick, title, testid }) {
  return (
    <button
      data-testid={testid}
      onClick={onClick}
      title={title}
      className={cx("relative w-10 h-10 flex items-center justify-center rounded-lg transition-colors duration-150",
        active ? "text-white" : "text-slate-500 hover:text-slate-200 hover:bg-white/5")}
      style={active ? { background: "var(--lf-active)" } : {}}
    >
      {active && <span className="absolute left-0 top-2 bottom-2 w-0.5 rounded-full" style={{ background: "var(--lf-accent)" }} />}
      <Icon size={18} strokeWidth={2} />
    </button>
  );
}

export function Empty({ icon: Icon, title, sub, action }) {
  return (
    <div className="flex-1 flex flex-col items-center justify-center text-center px-8 py-16">
      {Icon && <div className="w-12 h-12 rounded-xl flex items-center justify-center mb-4"
                    style={{ background: "var(--lf-card)", border: "1px solid var(--lf-border)" }}>
        <Icon size={22} className="text-slate-500" /></div>}
      <div className="lf-heading text-slate-200 text-base font-semibold">{title}</div>
      {sub && <div className="text-sm text-slate-500 mt-1.5 max-w-md">{sub}</div>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Spinner({ size = 14 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" className="lf-spin" style={{ color: "var(--lf-accent)" }}>
      <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round"
              strokeDasharray="44" strokeDashoffset="14" opacity="0.9" />
    </svg>
  );
}

export function ScoreRing({ score = 0, size = 44 }) {
  const color = score >= 80 ? "#10B981" : score >= 55 ? "#F59E0B" : "#EF4444";
  const r = size / 2 - 4;
  const circ = 2 * Math.PI * r;
  return (
    <svg width={size} height={size} className="-rotate-90">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#20242C" strokeWidth="4" />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="4"
              strokeLinecap="round" strokeDasharray={circ} strokeDashoffset={circ * (1 - score / 100)} />
    </svg>
  );
}
