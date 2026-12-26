import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LEDHOT · 读者选题",
  description: "从最近一次显控项目说起。告诉 LEDHOT 下一篇写什么最有用。",
  icons: { icon: "/favicon.svg" },
  robots: { index: false, follow: false },
};
export default function Layout({children}: {children: React.ReactNode}) {
  return <html lang="zh-CN"><body>{children}</body></html>;
}
