import { createContext, useContext, useMemo, useState } from "react";

const ToastContext = createContext(null);

const TYPE_STYLES = {
  INFO: "border-[color:var(--border)]",
  ERROR: "border-red-500/40",
  SUCCESS: "border-emerald-500/40",
  WARN: "border-orange-500/40"
};

function ToastItem({ toast }) {
  return (
    <div className={`surface-card min-w-[260px] px-4 py-3 ${TYPE_STYLES[toast.type] || TYPE_STYLES.INFO}`}>
      <div className="flex items-center justify-between gap-3">
        <span className="section-label">{toast.type}</span>
        <span className="text-[11px] text-tertiary">{toast.id}</span>
      </div>
      <p className="mt-2 text-sm text-primary">{toast.message}</p>
    </div>
  );
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const pushToast = (message, type = "INFO") => {
    const toast = {
      id: Date.now(),
      type,
      message
    };

    setToasts((current) => [...current, toast]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((item) => item.id !== toast.id));
    }, 3200);
  };

  const value = useMemo(() => ({ pushToast }), []);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed right-4 top-4 z-[100] flex flex-col gap-3">
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within ToastProvider.");
  }
  return context;
}
