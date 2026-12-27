import { useSyncExternalStore } from "react";

/** Petit état partagé entre écrans, sans Provider à ajouter dans app/_layout.tsx. */
export function createStore<T>(initial: T) {
  let value = initial;
  const listeners = new Set<() => void>();

  const get = () => value;
  const set = (next: T) => {
    value = next;
    listeners.forEach((listener) => listener());
  };
  const subscribe = (listener: () => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  };
  const use = () => useSyncExternalStore(subscribe, get, get);

  return { get, set, use, subscribe };
}
