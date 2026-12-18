import React from 'react'
import {
  Award,
  CheckCircle2,
  Download,
  ExternalLink,
  FileBadge,
  FileText,
  FlaskConical,
  Gauge,
  Globe2,
  ShieldCheck,
  Snowflake,
} from 'lucide-react'

/** Файлы: concrete-lab-frontend/public/docs/ */
const ACCREDITATION_PDF = '/docs/accreditation.pdf'
const ACCREDITATION_SCOPE_DOCX = '/docs/accreditation-scope.docx'
const BSCA_REGISTRY = 'https://bsca.by/ru/registry-testlab/all'

/** Аттестат уже в блоке выше — здесь только область и реестр */
const documentation = [
  {
    title: 'Область аккредитации',
    meta: 'DOCX: 51 КБ',
    href: ACCREDITATION_SCOPE_DOCX,
    external: false,
    icon: FileText,
  },
  {
    title: 'Область деятельности',
    meta: 'www.bsca.by',
    href: BSCA_REGISTRY,
    external: true,
    icon: Globe2,
  },
] as const

const About: React.FC = () => {
  return (
    <div className="py-8 md:py-14">
      <section className="overflow-hidden bg-navy text-white">
        <div className="grid lg:grid-cols-[1.05fr_.95fr]">
          <div className="p-8 sm:p-12 lg:p-16">
            <span className="section-eyebrow">О лаборатории</span>
            <h1 className="mt-2 text-4xl font-black leading-tight md:text-5xl">
              Испытательная лаборатория бетона
            </h1>
            <p className="mt-6 max-w-2xl text-lg leading-relaxed text-sky-100">
              БетонЛаб определяет прочность на сжатие (ГОСТ 10180, ГОСТ 28570)
              и показатели долговечности: морозостойкость и водонепроницаемость.
            </p>
          </div>
          <div className="min-h-[320px] bg-[linear-gradient(rgba(0,61,93,.35),rgba(0,61,93,.35)),url('https://cdn1.tenchat.ru/static/vbc-gostinder/2025-01-28/compressed/5e42afb4-1073-4e43-b5a7-fc9d63562a53.jpeg?width=720&height=720&fmt=webp')] bg-cover bg-center" />
        </div>
      </section>

      <section className="py-16 md:py-20">
        <div className="grid gap-12 lg:grid-cols-[.85fr_1.15fr]">
          <div>
            <span className="section-eyebrow">Наша миссия</span>
            <h2 className="section-title">Честные данные о прочности и долговечности</h2>
          </div>
          <div className="space-y-5 text-lg leading-relaxed text-slate-600">
            <p>
              Проводим сертификационные и производственные испытания бетона:
              кубы и образцы из конструкций, марки F и W — с официальным протоколом.
            </p>
            <p>
              Как у аккредитованных лабораторий: легитимные методики, фиксированный
              ход испытания и прослеживаемый цифровой архив в личном кабинете.
            </p>
          </div>
        </div>
      </section>

      <section className="border-y border-slate-200 bg-white py-16 md:py-20">
        <div className="mb-10 max-w-2xl">
          <span className="section-eyebrow">Документы</span>
          <h2 className="section-title">Аккредитация лаборатории</h2>
          <p className="mt-3 text-slate-600">
            Лаборатория подтверждает компетентность в области испытаний бетона.
            Ниже — сведения об аттестате и ссылка на электронный документ.
          </p>
        </div>

        <div className="grid gap-8 lg:grid-cols-[1.1fr_.9fr] lg:items-stretch">
          <article className="relative overflow-hidden border-2 border-navy/15 bg-[#f8fbfd] p-8 sm:p-10">
            <div className="pointer-events-none absolute inset-3 border border-primary/25" />
            <div className="relative space-y-6 text-center">
              <div className="mx-auto grid h-14 w-14 place-items-center bg-navy text-white">
                <Award size={28} />
              </div>
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.2em] text-slate-500">
                  Аттестат аккредитации
                </p>
                <h3 className="mt-2 text-2xl font-black text-navy sm:text-3xl">
                  BY/112 02.01.0000
                </h3>
              </div>
              <p className="mx-auto max-w-md text-sm leading-relaxed text-slate-600">
                Испытательная лаборатория «БетонЛаб» аккредитована на проведение
                испытаний бетона: прочность на сжатие, морозостойкость,
                водонепроницаемость, образцы из конструкций.
              </p>
              <dl className="mx-auto grid max-w-lg gap-3 text-left sm:grid-cols-2">
                {[
                  ['Область', 'Прочность и долговечность бетона'],
                  ['Статус', 'Действует'],
                  ['Выдан', '01.01.2025'],
                  ['Действует до', '01.01.2030'],
                ].map(([label, value]) => (
                  <div key={label} className="border border-slate-200 bg-white px-4 py-3">
                    <dt className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                      {label}
                    </dt>
                    <dd className="mt-1 font-semibold text-navy">{value}</dd>
                  </div>
                ))}
              </dl>
              <p className="text-xs text-slate-400">
                Учебный макет для проекта. Замените номер и даты на реальные.
              </p>
            </div>
          </article>

          <div className="flex flex-col justify-between gap-6 bg-navy p-8 text-white sm:p-10">
            <div>
              <FileBadge className="text-sky-300" size={32} />
              <h3 className="mt-5 text-xl font-black">Электронный документ</h3>
              <p className="mt-3 text-sm leading-relaxed text-sky-100">
                Электронная копия аттестата доступна для просмотра и скачивания.
                При необходимости замените файл{' '}
                <code className="rounded bg-white/10 px-1.5 py-0.5 text-sky-50">
                  public/docs/accreditation.pdf
                </code>
                .
              </p>
              <ul className="mt-5 space-y-2 text-sm text-sky-100">
                <li className="flex gap-2">
                  <CheckCircle2 className="mt-0.5 shrink-0 text-sky-300" size={16} />
                  ГОСТ 10180, ГОСТ 10060, ГОСТ 12730.5, ГОСТ 28570
                </li>
                <li className="flex gap-2">
                  <CheckCircle2 className="mt-0.5 shrink-0 text-sky-300" size={16} />
                  Протоколы с расчётом в личном кабинете
                </li>
                <li className="flex gap-2">
                  <CheckCircle2 className="mt-0.5 shrink-0 text-sky-300" size={16} />
                  Прослеживаемость результатов
                </li>
              </ul>
            </div>
            <a
              href={ACCREDITATION_PDF}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center justify-center gap-2 bg-white px-6 py-3 font-bold text-navy transition hover:bg-sky-100"
            >
              <Download size={18} />
              Открыть сертификат (PDF)
            </a>
          </div>
        </div>

        <div className="mt-14">
          <span className="section-eyebrow">Документация</span>
          <h2 className="section-title">Документы и реестр</h2>
          <p className="mt-3 max-w-2xl text-slate-600">
            Область аккредитации (перечень испытаний по ГОСТ) и запись в реестре БСЦА.
            Аттестат открывается кнопкой выше.
          </p>
          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            {documentation.map(({ title, meta, href, external, icon: Icon }) => (
              <a
                key={title}
                href={href}
                target="_blank"
                rel="noreferrer"
                className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-6 shadow-[0_8px_24px_rgba(0,42,67,.06)] transition hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-[0_12px_28px_rgba(0,42,67,.1)]"
              >
                <Icon
                  className="pointer-events-none absolute -right-2 -top-1 text-sky-100 transition group-hover:text-sky-200"
                  size={88}
                  strokeWidth={1.25}
                />
                <div className="relative">
                  <h3 className="text-lg font-extrabold text-navy">{title}</h3>
                  <p className="mt-3 text-xs font-bold uppercase tracking-[0.14em] text-slate-400">
                    {meta}
                  </p>
                  <span className="mt-5 inline-flex items-center gap-1.5 text-sm font-bold text-primary">
                    Ознакомиться
                    {external ? <ExternalLink size={14} /> : <Download size={14} />}
                  </span>
                </div>
              </a>
            ))}
          </div>
          <p className="mt-4 text-xs text-slate-400">
            Область аккредитации: файл из проекта «БетонЛаб. 2025.01.01 Описание области».
            Аттестат PDF в <code className="rounded bg-slate-100 px-1">public/docs/</code> можно заменить на реальный.
          </p>
        </div>
      </section>

      <section className="bg-[#eaf2f5] px-6 py-14 sm:px-10">
        <h2 className="text-2xl font-black text-navy">Наши принципы работы</h2>
        <div className="mt-9 grid gap-5 sm:grid-cols-2">
          {[
            [Gauge, 'Прочность', 'ГОСТ 10180 — кубы; ГОСТ 28570 — керны и выпилки из конструкций.'],
            [Snowflake, 'Долговечность', 'Морозостойкость (ГОСТ 10060) и водонепроницаемость (ГОСТ 12730.5).'],
            [FlaskConical, 'Легитимность', 'Протоколы установленного образца с автоматическим расчётом показателей.'],
            [ShieldCheck, 'Прослеживаемость', 'Заявки, статусы оплаты и архив протоколов — в личном кабинете.'],
          ].map(([Icon, title, text]) => {
            const CardIcon = Icon as typeof Gauge
            return (
              <article key={String(title)} className="bg-white p-6">
                <CardIcon className="text-primary" size={27} />
                <h3 className="mt-4 text-lg font-extrabold text-navy">{String(title)}</h3>
                <p className="mt-2 leading-relaxed text-slate-600">{String(text)}</p>
              </article>
            )
          })}
        </div>
      </section>

      <section className="py-16">
        <h2 className="section-title">Почему выбирают БетонЛаб</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          {[
            'Только бетон: прочность и долговечность',
            'Методики ГОСТ 10180, ГОСТ 28570, ГОСТ 10060, ГОСТ 12730.5',
            'Официальные протоколы с расчётом показателей',
            'Заявки, оплата и архив — в личном кабинете',
          ].map((item) => (
            <div key={item} className="flex items-center gap-3 border border-slate-200 bg-white p-5 font-semibold text-navy">
              <CheckCircle2 className="shrink-0 text-primary" size={21} />
              {item}
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

export default About
