import Link from "next/link";
import type { ReactNode } from "react";
import { api } from "./api";
import { AstraEmblem } from "./report-widgets";

export const WRAP = "mx-auto max-w-5xl px-6 sm:px-10";

/** The Obsidian band shared by the signed-in pages. */
export function SiteHeader({ home, onError, children }: {
  home: string;
  onError: (error: unknown) => void;
  children: ReactNode;
}) {
  async function logout() {
    try {
      await api("auth/logout", {});
      window.location.replace("/");
    } catch (e) {
      onError(e);
    }
  }
  return (
    <header
      className="bg-obsidian text-parchment"
      style={{
        backgroundImage:
          "radial-gradient(ellipse 68% 80% at 76% 0%, rgba(196, 164, 108, 0.14) 0%, rgba(7, 8, 11, 0) 70%)",
      }}
    >
      <div className={WRAP + " flex items-center justify-between gap-4 border-b border-brass-light/20 py-6"}>
        <Link href={home} className="flex items-center gap-3">
          <AstraEmblem className="size-5 text-brass-light" />
          <span className="font-calligraphic text-2xl tracking-[0.14em]">ASTRA</span>
        </Link>
        <button
          type="button"
          onClick={logout}
          className="cursor-pointer rounded-none border border-brass-light/35 px-4 py-2 text-[13px] text-parchment/85 hover:border-brass-light"
        >
          Log out
        </button>
      </div>
      {children}
    </header>
  );
}
