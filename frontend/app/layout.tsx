import type { Metadata } from 'next';
import { Providers } from './providers';
import { Sidebar } from '@/components/Sidebar';
import './globals.css';

export const metadata: Metadata = {
  title: 'AI Knowledge Ops — Intelligent Document Platform',
  description:
    'Production-grade RAG platform for document ingestion, intelligent querying, and proactive AI insights.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="flex h-screen overflow-hidden" suppressHydrationWarning>
        <Providers>
          <Sidebar />
          <main className="flex-1 overflow-y-auto">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
