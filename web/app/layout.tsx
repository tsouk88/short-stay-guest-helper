import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Guest reply assistant",
  description: "Draft replies to guest messages, approved by the host",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <nav className="border-b border-stone-200 bg-white">
          <div className="mx-auto flex max-w-3xl gap-6 px-6 py-4 text-sm">
            <Link href="/" className="font-medium hover:underline">
              Guest message
            </Link>
            <Link href="/approve" className="font-medium hover:underline">
              Approvals
            </Link>
          </div>
        </nav>
        <main className="mx-auto max-w-3xl px-6 py-10">{children}</main>
      </body>
    </html>
  );
}
