import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MeetingIQ — AI Meeting Intelligence",
  description: "Turn meeting conversations into searchable decisions and actions.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
