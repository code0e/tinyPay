import { LockKeyhole, ShieldCheck, Smartphone } from 'lucide-react'
import { CheckoutPanel } from '../components/checkout/CheckoutPanel'
import { AppLayout } from '../layouts/AppLayout'

const highlights = [
  {
    icon: Smartphone,
    title: 'Designed for small payments',
    copy: 'Pick a configured amount, add your details, and continue when you are ready.',
  },
  {
    icon: LockKeyhole,
    title: 'Nothing is charged yet',
    copy: 'Continue records a pending checkout. tinyPay confirms payment only after verification.',
  },
  {
    icon: ShieldCheck,
    title: 'Status stays honest',
    copy: 'Success is never inferred from a return link. The backend remains the source of truth.',
  },
]

export function HomePage() {
  return (
    <AppLayout>
      <div className="tp-enter grid items-start gap-12 lg:grid-cols-[minmax(0,1.1fr)_minmax(21rem,26rem)] lg:gap-16">
        <section className="max-w-xl">
          <p className="text-xs font-medium tracking-[0.18em] text-muted uppercase">
            tinyPay
          </p>
          <h1 className="mt-4 font-serif text-4xl font-normal tracking-tight text-ink sm:text-5xl sm:leading-[1.12]">
            Payments, made simple.
          </h1>
          <p className="mt-5 max-w-md text-base leading-7 text-muted">
            Choose an amount and complete your payment securely with tinyPay.
          </p>

          <ul className="mt-10 grid gap-6">
            {highlights.map((item) => {
              const Icon = item.icon
              return (
                <li key={item.title} className="flex gap-4">
                  <span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-full border border-line bg-card text-brand">
                    <Icon className="size-4" aria-hidden="true" />
                  </span>
                  <span>
                    <span className="block text-sm font-semibold text-ink">{item.title}</span>
                    <span className="mt-1 block text-sm leading-6 text-muted">{item.copy}</span>
                  </span>
                </li>
              )
            })}
          </ul>
        </section>

        <CheckoutPanel />
      </div>
    </AppLayout>
  )
}
