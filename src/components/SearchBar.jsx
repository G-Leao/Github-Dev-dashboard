import { useEffect, useRef, useState } from "react";
import Icon from "./Icon";

export default function SearchBar({ onSearch }) {
  const [value, setValue] = useState("");
  const input = useRef(null);

  useEffect(() => {
    const onKey = (e) => {
      const tag = document.activeElement?.tagName;
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(tag)) {
        e.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const submit = (e) => {
    e.preventDefault();
    const v = value.trim().replace(/^@/, "");
    if (v) {
      onSearch(v);
      setValue("");
    }
  };

  return (
    <form className="search" onSubmit={submit} role="search">
      <label className="search-input" htmlFor="search">
        <Icon name="search" size={16} />
        <input id="search" ref={input} value={value} onChange={(e) => setValue(e.target.value)}
          placeholder="Buscar desenvolvedor (atalho: /)" aria-label="Buscar desenvolvedor" maxLength={39} />
      </label>
      <button type="submit" className="btn">Buscar</button>
    </form>
  );
}
