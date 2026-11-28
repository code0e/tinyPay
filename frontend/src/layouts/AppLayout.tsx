import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { Wordmark } from '../components/brand/Wordmark'

type AppLayoutProps = {
  children: ReactNode
}

const navClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-2.5 py-1.5 text-sm tracking-tight outline-none transition duration-200 focus-visible:ring-2 focus-visible:ring-brand/40 ${
    isActive ? 'font-semibold text-ink' : 'font-medium text-muted hover:text-ink'
  }`

export function AppLayout({ children }: AppLayoutProps) {
  return (
    <div className="flex min-h-svh flex-col bg-paper text-ink">
      <header className="border-b border-line bg-paper">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Wordmark />
          <nav className="flex items-center gap-1" aria-label="Primary">
            <NavLink to="/" className={navClass} end>
              {({ isActive }) => (
                <span className="relative inline-flex flex-col items-center">
                  Pay
                  <span
                    className={`mt-1 h-px w-full bg-brand transition duration-200 ${isActive ? 'opacity-100' : 'opacity-0'}`}
                    aria-hidden="true"
                  />
                </span>
              )}
            </NavLink>
            <NavLink to="/transactions" className={navClass}>
              {({ isActive }) => (
                <span className="relative inline-flex flex-col items-center">
                  History
                  <span
                    className={`mt-1 h-px w-full bg-brand transition duration-200 ${isActive ? 'opacity-100' : 'opacity-0'}`}
                    aria-hidden="true"
                  />
                </span>
              )}
            </NavLink>
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6 sm:py-12">{children}</main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-5xl flex-col gap-1 px-4 py-5 text-xs leading-5 text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>Payment status always comes from tinyPay, never from this page alone.</p>
          <p>This device stores checkout references only.</p>
        </div>
      </footer>
    </div>
  )
}
