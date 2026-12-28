import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Cormorant_Garamond, Plus_Jakarta_Sans, Tiro_Devanagari_Sanskrit, Yatra_One } from "next/font/google";
import "./style.css";

const yatra = Yatra_One({ weight: "400", subsets: ["latin", "devanagari"], variable: "--font-yatra" });
const tiro = Tiro_Devanagari_Sanskrit({
  weight: "400",
  style: ["normal", "italic"],
  subsets: ["latin", "devanagari"],
  variable: "--font-tiro",
});
const cormorant = Cormorant_Garamond({
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
  subsets: ["latin"],
  variable: "--font-cormorant-garamond",
});
const jakarta = Plus_Jakarta_Sans({ weight: ["400", "500"], subsets: ["latin"], variable: "--font-jakarta" });
const fonts = [yatra, tiro, cormorant, jakarta].map((font) => font.variable).join(" ");

export const metadata: Metadata = {
  title: "ASTRA · Chart services",
  description:
    "Your birth charts, planetary periods and personal natal reports.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={fonts}>
      <body>{children}</body>
    </html>
  );
}
