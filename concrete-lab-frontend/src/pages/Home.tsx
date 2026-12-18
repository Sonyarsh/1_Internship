import { LocationMap } from '../components/LocationMap';
import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import axios from 'axios'
import {
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Cylinder,
  Droplets,
  FlaskConical,
  Gauge,
  ShieldCheck,
  Snowflake,
} from 'lucide-react'
import { createContactRequest } from '../api/contact'
import { createServiceOrder, type ServiceKey } from '../api/serviceOrders'
import type { User } from '../api/auth'

const SERVICE_OPTIONS = [
  'Испытание на сжатие',
  'Морозостойкость',
  'Водонепроницаемость',
  'Испытание на сжатие в конструкциях',
  'Другое',
]

const ORDER_SERVICE_OPTIONS: { key: ServiceKey; label: string }[] = [
  { key: 'compression', label: 'Испытание на сжатие (ГОСТ 10180) — от 50 BYN' },
  { key: 'frost', label: 'Морозостойкость (ГОСТ 10060-2012) — от 120 BYN' },
  { key: 'waterproof', label: 'Водонепроницаемость (ГОСТ 12730.5-2018) — от 100 BYN' },
  { key: 'core', label: 'Испытание на сжатие в конструкциях / керны (ГОСТ 28570-2019) — от 90 BYN' },
]

type FormMode = 'contact' | 'order'

interface HomeProps {
  user?: User | null
}

const Home: React.FC<HomeProps> = ({ user = null }) => {
  const [formMode, setFormMode] = useState<FormMode>('contact')
  const [name, setName] = useState(user?.name ?? '')
  const [phone, setPhone] = useState(user?.phone ?? '')
  const [email, setEmail] = useState(user?.email ?? '')
  const [serviceType, setServiceType] = useState('')
  const [serviceKey, setServiceKey] = useState<ServiceKey | ''>('')
  const [quantity, setQuantity] = useState('1')
  const [message, setMessage] = useState('')
  const [sending, setSending] = useState(false)
  const [formError, setFormError] = useState('')
  const [formSuccess, setFormSuccess] = useState(false)
  const [createdOrderId, setCreatedOrderId] = useState<number | null>(null)
  const [copiedKey, setCopiedKey] = useState<'phone' | 'email' | null>(null)

  useEffect(() => {
    if (!user) return
    setName((prev) => prev || user.name || '')
    setEmail((prev) => prev || user.email || '')
    setPhone((prev) => prev || user.phone || '')
  }, [user])

  async function copyContact(key: 'phone' | 'email', value: string) {
    try {
      await navigator.clipboard.writeText(value)
      setCopiedKey(key)
      window.setTimeout(() => setCopiedKey(null), 2000)
    } catch {
      /* нет доступа к буферу — tel/mailto всё равно сработают */
    }
  }

  const services = [
    {
      icon: Gauge,
      title: 'Прочность на сжатие',
      text: 'Контрольные образцы-кубы по ГОСТ 10180: фактическая прочность и класс бетона.',
    },
    {
      icon: Cylinder,
      title: 'Прочность в конструкциях',
      text: 'Керны и выпилки из изделий и конструкций по ГОСТ 28570 с приведением к базовому кубу.',
    },
    {
      icon: Snowflake,
      title: 'Морозостойкость',
      text: 'Марка F по ГОСТ 10060: циклы замораживания–оттаивания, прочность и потеря массы.',
    },
    {
      icon: Droplets,
      title: 'Водонепроницаемость',
      text: 'Марка W методом мокрого пятна по ГОСТ 12730.5 — давление без фильтрации.',
    },
  ]

  const steps = [
    ['01', 'Заявка', 'Уточняем объект, вид испытания и необходимые нормативы.'],
    ['02', 'Отбор образцов', 'Принимаем образцы или организуем выезд специалиста.'],
    ['03', 'Испытание', 'Проводим измерения на поверенном оборудовании.'],
    ['04', 'Протокол', 'Выдаём документированные результаты и расчёты.'],
  ]

  function switchMode(mode: FormMode) {
    setFormMode(mode)
    setFormError('')
    setFormSuccess(false)
    setCreatedOrderId(null)
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setFormError('')
    setFormSuccess(false)
    setCreatedOrderId(null)
    setSending(true)
    try {
      if (formMode === 'order') {
        if (!serviceKey) {
          setFormError('Выберите вид испытания из списка.')
          setSending(false)
          return
        }
        const created = await createServiceOrder({
          name: name.trim(),
          phone: phone.trim() || null,
          email: email.trim(),
          service_key: serviceKey,
          quantity: Math.max(1, Math.min(50, Number(quantity) || 1)),
          message: message.trim() || null,
        })
        setCreatedOrderId(created.id)
        setServiceKey('')
        setQuantity('1')
        setMessage('')
      } else {
        await createContactRequest({
          name,
          phone: phone || undefined,
          email,
          service_type: serviceType || undefined,
          message,
        })
        setFormSuccess(true)
        setServiceType('')
        setMessage('')
      }
      if (!user) {
        setName('')
        setPhone('')
        setEmail('')
      }
    } catch (err) {
      if (axios.isAxiosError(err) && typeof err.response?.data?.detail === 'string') {
        setFormError(err.response.data.detail)
      } else {
        setFormError('Не удалось отправить заявку. Проверьте поля и что API запущен.')
      }
    } finally {
      setSending(false)
    }
  }

  return (
    <div>
      <section className="relative min-h-[610px] overflow-hidden bg-navy">
        <img
          src="https://cdn1.tenchat.ru/static/vbc-gostinder/2025-01-28/compressed/5e42afb4-1073-4e43-b5a7-fc9d63562a53.jpeg?width=720&height=720&fmt=webp"
          alt="Лабораторные испытания бетона"
          className="absolute inset-0 h-full w-full object-cover"
        />
        <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(0,42,67,.96)_0%,rgba(0,61,93,.82)_46%,rgba(0,61,93,.18)_100%)]" />

        <div className="site-container relative flex min-h-[610px] items-center py-20">
          <div className="max-w-2xl text-white">
            <span className="section-eyebrow">Испытательная лаборатория · Минск</span>
            <h1 className="mt-2 text-4xl font-black leading-[1.08] sm:text-5xl lg:text-6xl">
              Испытания бетона: прочность и долговечность
            </h1>
            <p className="mt-6 text-xl font-semibold leading-relaxed text-sky-100">
              Сжатие по ГОСТ 10180 и 28570, морозостойкость и водонепроницаемость —
              с официальным протоколом.
            </p>
            <p className="mt-3 max-w-xl leading-relaxed text-slate-200">
              От образца или керна до расчёта и сохранённого протокола в личном кабинете.
            </p>
            <div className="mt-9 flex flex-col gap-3 sm:flex-row">
              <Link
                to="/services"
                className="inline-flex items-center justify-center gap-2 rounded-md bg-primary px-7 py-3.5 font-bold text-white shadow-lg transition hover:bg-sky-600"
              >
                Наши услуги <ArrowRight size={18} />
              </Link>
              <Link
                to="/profile"
                className="inline-flex items-center justify-center rounded-md border border-white/50 bg-white/5 px-7 py-3.5 font-bold text-white backdrop-blur transition hover:bg-white/15"
              >
                Личный кабинет
              </Link>
            </div>
          </div>
        </div>
      </section>

      <section className="border-b border-slate-200 bg-white">
        <div className="site-container grid grid-cols-2 gap-6 py-8 md:grid-cols-4">
          {[
            ['ГОСТ 10180 / 28570', 'прочность на сжатие'],
            ['ГОСТ 10060', 'морозостойкость'],
            ['ГОСТ 12730.5', 'водонепроницаемость'],
            ['Протоколы', 'личный кабинет'],
          ].map(([title, text]) => (
            <div key={title}>
              <p className="text-lg font-black text-navy">{title}</p>
              <p className="text-sm text-slate-500">{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-slate-50 py-16">
        <div className="site-container">
          <div className="max-w-2xl">
            <p className="section-eyebrow">Область испытаний</p>
            <h2 className="section-title">Прочность и долговечность бетона</h2>
            <p className="mt-3 text-slate-600">
              Четыре вида испытаний по ГОСТ: от приёмки образца до протокола
              с расчётными показателями.
            </p>
          </div>
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {services.map(({ icon: Icon, title, text }) => (
              <article key={title} className="border border-slate-200 bg-white p-6">
                <Icon className="text-primary" size={28} />
                <h3 className="mt-4 text-lg font-extrabold text-navy">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{text}</p>
                <Link to="/services" className="mt-4 inline-flex items-center gap-1 text-sm font-bold text-primary">
                  Подробнее <ArrowRight size={14} />
                </Link>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="bg-white py-16">
        <div className="site-container grid items-center gap-10 lg:grid-cols-2">
          <div>
            <p className="section-eyebrow">Подход</p>
            <h2 className="section-title">Результаты, на которые можно опереться</h2>
            <p className="mt-4 leading-relaxed text-slate-600">
              Специализируемся на прочности бетона (лабораторные кубы и образцы из
              конструкций) и показателях долговечности — морозостойкости и водонепроницаемости.
            </p>
            <ul className="mt-6 space-y-4">
              {[
                [
                  'Легитимность',
                  'Официальные протоколы установленного образца по методикам ГОСТ.',
                ],
                [
                  'Узкая специализация',
                  'Только бетон: ГОСТ 10180, 28570, 10060 и 12730.5.',
                ],
                [
                  'Прозрачные расчёты',
                  'Показатели прочности, марки F и W считаются автоматически.',
                ],
                [
                  'Цифровой архив',
                  'Заявки, статусы оплаты и протоколы — в личном кабинете.',
                ],
              ].map(([title, text]) => (
                <li key={title} className="flex gap-3">
                  <CheckCircle2 className="mt-0.5 shrink-0 text-primary" size={20} />
                  <div>
                    <h3 className="font-bold text-navy">{title}</h3>
                    <p className="text-sm text-slate-600">{text}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {[
              { icon: ShieldCheck, title: 'Протоколы по ГОСТ' },
              { icon: FlaskConical, title: 'Прочность бетона' },
              { icon: ClipboardCheck, title: 'Долговечность' },
              { icon: Gauge, title: 'Расчёт показателей' },
            ].map(({ icon: Icon, title }) => (
              <div key={title} className="border border-slate-200 bg-slate-50 p-6">
                <Icon className="text-primary" size={26} />
                <p className="mt-3 font-extrabold text-navy">{title}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="bg-navy py-16 text-white">
        <div className="site-container">
          <p className="text-sm font-bold uppercase tracking-widest text-sky-200">Процесс</p>
          <h2 className="mt-2 text-3xl font-black">Четыре шага до результата</h2>
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map(([num, title, text]) => (
              <div key={num} className="border border-white/15 bg-white/5 p-6">
                <p className="text-3xl font-black text-primary">{num}</p>
                <h3 className="mt-3 text-lg font-extrabold">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-300">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="contacts" className="bg-primary py-16 text-white">
        <div className="site-container grid gap-10 lg:grid-cols-2 lg:items-start">
          <div>
            <p className="text-sm font-bold uppercase tracking-widest text-sky-100">Свяжитесь с нами</p>
            <h2 className="mt-2 text-3xl font-black">Есть образец или задача по испытанию?</h2>
            <p className="mt-3 text-sky-100">
              Оставьте заявку — обсудим объект и подберём вид испытания по ГОСТ.
            </p>
            <div className="relative z-10 mt-8 flex flex-wrap gap-3">
              <a
                href="tel:+375447778899"
                title="Позвонить или скопировать номер"
                onClick={() => void copyContact('phone', '+375 44 777 88 99')}
                className="inline-flex cursor-pointer items-center rounded-md bg-white px-6 py-3 font-bold text-primary transition hover:bg-sky-50 active:scale-[0.98]"
              >
                {copiedKey === 'phone' ? 'Номер скопирован' : '+375 44 777 88 99'}
              </a>
              <a
                href="mailto:betonlab@gmail.com"
                title="Написать или скопировать email"
                onClick={() => void copyContact('email', 'betonlab@gmail.com')}
                className="inline-flex cursor-pointer items-center rounded-md border border-white/60 px-6 py-3 font-bold text-white transition hover:bg-white/10 active:scale-[0.98]"
              >
                {copiedKey === 'email' ? 'Email скопирован' : 'betonlab@gmail.com'}
              </a>
            </div>

            {/* Блок с картой */}
            <div className="mt-8">
              <LocationMap
                lat={53.8701}
                lng={27.6628}
                title="БЕТОНЛАБ — Испытательная лаборатория"
                address="220004, г. Минск, ул. Строителей, 28"
                darkTheme={true}
              />
            </div>
          </div>

          <form
            onSubmit={handleSubmit}
            className="space-y-4 rounded-md bg-white p-6 text-slate-800 shadow-lg"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-lg font-extrabold text-navy">
                {formMode === 'order' ? 'Оформление заказа на испытание' : 'Заявка на испытание'}
              </h3>
            </div>

            <div
              role="tablist"
              aria-label="Режим заявки"
              className="grid grid-cols-2 gap-1 rounded-md bg-[#f3f7f9] p-1"
            >
              <button
                type="button"
                role="tab"
                aria-selected={formMode === 'contact'}
                onClick={() => switchMode('contact')}
                className={`rounded px-3 py-2 text-xs font-bold transition sm:text-sm ${formMode === 'contact'
                  ? 'bg-white text-navy shadow-sm'
                  : 'text-slate-600 hover:text-navy'
                  }`}
              >
                Задать вопрос / Консультация
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={formMode === 'order'}
                onClick={() => switchMode('order')}
                className={`rounded px-3 py-2 text-xs font-bold transition sm:text-sm ${formMode === 'order'
                  ? 'bg-primary text-white shadow-sm'
                  : 'text-slate-600 hover:text-navy'
                  }`}
              >
                Заказать испытание
              </button>
            </div>

            <div>
              <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="contact-name">
                Имя *
              </label>
              <input
                id="contact-name"
                className="lab-input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                minLength={2}
                placeholder="Как к вам обращаться"
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="contact-phone">
                  Телефон
                </label>
                <input
                  id="contact-phone"
                  className="lab-input"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+375 …"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="contact-email">
                  Email *
                </label>
                <input
                  id="contact-email"
                  type="email"
                  className="lab-input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  placeholder="you@example.com"
                />
              </div>
            </div>

            {formMode === 'order' ? (
              <div className="grid gap-4 sm:grid-cols-[1fr_130px]">
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="order-service-key">
                    Услуга / вид испытания *
                  </label>
                  <select
                    id="order-service-key"
                    className="lab-input"
                    value={serviceKey}
                    onChange={(e) => setServiceKey(e.target.value as ServiceKey | '')}
                    required
                  >
                    <option value="">Выберите испытание</option>
                    {ORDER_SERVICE_OPTIONS.map((opt) => (
                      <option key={opt.key} value={opt.key}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="order-quantity">
                    Серий / шт. *
                  </label>
                  <input
                    id="order-quantity"
                    type="number"
                    min={1}
                    max={50}
                    required
                    className="lab-input"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                  />
                </div>
              </div>
            ) : (
              <div>
                <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="contact-service">
                  Вид услуги
                </label>
                <select
                  id="contact-service"
                  className="lab-input"
                  value={serviceType}
                  onChange={(e) => setServiceType(e.target.value)}
                >
                  <option value="">Не выбрано</option>
                  {SERVICE_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div>
              <label className="mb-1 block text-sm font-semibold text-slate-700" htmlFor="contact-message">
                {formMode === 'order' ? 'Комментарий к заказу' : 'Сообщение *'}
              </label>
              <textarea
                id="contact-message"
                className="lab-input min-h-[110px] resize-y"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                required={formMode === 'contact'}
                minLength={formMode === 'contact' ? 5 : undefined}
                maxLength={1000}
                placeholder={
                  formMode === 'order'
                    ? 'Объект, класс бетона, количество образцов или пожелания (необязательно)'
                    : 'Кратко опишите задачу или объект'
                }
              />
            </div>

            {formError && <p className="text-sm font-semibold text-accent">{formError}</p>}
            {formSuccess && (
              <p className="text-sm font-semibold text-emerald-700">
                Сообщение отправлено. Мы свяжемся с вами.
              </p>
            )}
            {createdOrderId !== null && (
              <div className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
                <p className="font-bold">Заказ №{createdOrderId} оформлен!</p>
                <p className="mt-1 text-xs leading-relaxed text-emerald-800">
                  Статус заказа и готовность протокола можно отслеживать в личном кабинете
                  (при регистрации или входе с тем же email/телефоном) или через AI-помощника.
                </p>
              </div>
            )}
            <button type="submit" className="lab-button-primary w-full sm:w-auto" disabled={sending}>
              {sending
                ? 'Отправка…'
                : formMode === 'order'
                  ? 'Оформить заказ'
                  : 'Отправить заявку'}
            </button>
          </form>
        </div>
      </section>
    </div>
  )
}

export default Home
