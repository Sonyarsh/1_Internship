import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { User, Settings, LogOut, Package, FlaskConical, ClipboardList, Send, RefreshCw } from 'lucide-react'
import axios from 'axios'
import {
  changePassword,
  createTelegramLink,
  fetchMe,
  getToken,
  saveSession,
  saveUser,
  type User as AuthUser,
  unlinkTelegram,
  updateProfile,
} from '../api/auth'
import { fetchRecords } from '../api/concrete'
import { fetchFrostTests } from '../api/frost'
import { fetchWaterproofTests } from '../api/waterproof'
import { fetchCoreTests } from '../api/core'
import {
  fetchMyServiceOrders,
  ORDER_STATUS_LABEL,
  PAYMENT_STATUS_LABEL,
  ServiceOrder,
} from '../api/serviceOrders'
import { COUNTRY_CODES, findCountry, splitPhone } from '../phone'
import PasswordInput from '../components/PasswordInput'

type Tab = 'profile' | 'protocols' | 'serviceOrders' | 'settings'

type ProfileOrder = {
  key: string
  id: number
  kind: string
  applicant: string
  concreteClass: string
  summary: string
  href: string
}

interface ProfileProps {
  user: AuthUser | null
  onLogout: () => void
  onUserUpdate: (user: AuthUser) => void
}

const Profile: React.FC<ProfileProps> = ({ user, onLogout, onUserUpdate }) => {
  const [tab, setTab] = useState<Tab>('profile')

  const initialPhone = splitPhone(user?.phone)
  const [name, setName] = useState(user?.name ?? '')
  const [countryCode, setCountryCode] = useState(initialPhone.code)
  const [phoneLocal, setPhoneLocal] = useState(initialPhone.local)
  const [nameMsg, setNameMsg] = useState('')
  const [nameError, setNameError] = useState('')
  const [nameLoading, setNameLoading] = useState(false)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passMsg, setPassMsg] = useState('')
  const [passError, setPassError] = useState('')
  const [passLoading, setPassLoading] = useState(false)

  const [orders, setOrders] = useState<ProfileOrder[]>([])
  const [ordersLoading, setOrdersLoading] = useState(false)
  const [ordersError, setOrdersError] = useState('')

  const [serviceOrders, setServiceOrders] = useState<ServiceOrder[]>([])
  const [serviceLoading, setServiceLoading] = useState(false)
  const [serviceError, setServiceError] = useState('')

  const [tgLoading, setTgLoading] = useState(false)
  const [tgError, setTgError] = useState('')
  const [tgMsg, setTgMsg] = useState('')
  const [tgPolling, setTgPolling] = useState(false)

  const refreshCurrentUser = async () => {
    try {
      const fresh = await fetchMe()
      saveUser(fresh)
      onUserUpdate(fresh)
      return fresh
    } catch {
      return null
    }
  }

  useEffect(() => {
    if (!user || tab !== 'profile') return
    void refreshCurrentUser()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab])

  useEffect(() => {
    if (!tgPolling) return
    let cancelled = false
    const interval = window.setInterval(async () => {
      const fresh = await refreshCurrentUser()
      if (!cancelled && fresh?.telegram_id) {
        setTgPolling(false)
        setTgMsg('Telegram успешно подключён')
      }
    }, 3000)
    const stopTimer = window.setTimeout(() => {
      setTgPolling(false)
    }, 120000)

    const onFocus = () => {
      void refreshCurrentUser().then((fresh) => {
        if (!cancelled && fresh?.telegram_id) {
          setTgPolling(false)
          setTgMsg('Telegram успешно подключён')
        }
      })
    }
    window.addEventListener('focus', onFocus)

    return () => {
      cancelled = true
      window.clearInterval(interval)
      window.clearTimeout(stopTimer)
      window.removeEventListener('focus', onFocus)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tgPolling])

  useEffect(() => {
    if (!user) return
    const parsed = splitPhone(user.phone)
    setName(user.name)
    setCountryCode(parsed.code)
    setPhoneLocal(parsed.local)
  }, [user])

  useEffect(() => {
    if (!user || tab !== 'protocols') return
    let cancelled = false
    ;(async () => {
      setOrdersLoading(true)
      setOrdersError('')
      try {
        const [compression, frost, waterproof, core] = await Promise.all([
          fetchRecords(),
          fetchFrostTests(),
          fetchWaterproofTests(),
          fetchCoreTests(),
        ])
        if (cancelled) return
        const rows: ProfileOrder[] = [
          ...compression.map((r) => ({
            key: `compression-${r.id}`,
            id: r.id,
            kind: 'Сжатие (кубы)',
            applicant: r.applicant_info,
            concreteClass: r.concrete_class,
            summary:
              r.fc_cube_batch_i_sample_j_series_k != null
                ? `fc = ${r.fc_cube_batch_i_sample_j_series_k.toFixed(2)} МПа`
                : '—',
            href: `/tests/compression/${r.id}`,
          })),
          ...frost.map((r) => ({
            key: `frost-${r.id}`,
            id: r.id,
            kind: 'Морозостойкость',
            applicant: r.applicant_info,
            concreteClass: r.concrete_class,
            summary: r.achieved_mark || r.conclusion || '—',
            href: `/tests/frost/${r.id}`,
          })),
          ...waterproof.map((r) => ({
            key: `waterproof-${r.id}`,
            id: r.id,
            kind: 'Водонепроницаемость',
            applicant: r.applicant_info,
            concreteClass: r.concrete_class,
            summary: r.achieved_mark || r.conclusion || '—',
            href: `/tests/waterproof/${r.id}`,
          })),
          ...core.map((r) => ({
            key: `core-${r.id}`,
            id: r.id,
            kind: 'Сжатие в конструкциях',
            applicant: r.applicant_info,
            concreteClass: r.concrete_class,
            summary:
              r.series_strength_mpa != null
                ? `Rср = ${r.series_strength_mpa} МПа`
                : r.structure_name || '—',
            href: `/tests/core/${r.id}`,
          })),
        ]
        rows.sort((a, b) => b.id - a.id || a.kind.localeCompare(b.kind, 'ru'))
        setOrders(rows)
      } catch (err) {
        if (!cancelled) {
          if (axios.isAxiosError(err) && err.response?.status === 401) {
            setOrdersError('Сессия истекла — войдите снова')
          } else {
            setOrdersError('Не удалось загрузить протоколы')
          }
        }
      } finally {
        if (!cancelled) setOrdersLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [user, tab])

  useEffect(() => {
    if (!user || tab !== 'serviceOrders') return
    let cancelled = false
    ;(async () => {
      setServiceLoading(true)
      setServiceError('')
      try {
        const data = await fetchMyServiceOrders()
        if (!cancelled) setServiceOrders(data)
      } catch (err) {
        if (!cancelled) {
          if (axios.isAxiosError(err) && err.response?.status === 401) {
            setServiceError('Сессия истекла — войдите снова')
          } else {
            setServiceError('Не удалось загрузить заявки')
          }
        }
      } finally {
        if (!cancelled) setServiceLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [user, tab])

  if (!user) {
    return (
      <div className="mx-auto max-w-xl py-20 text-center">
        <span className="section-eyebrow">Личный кабинет</span>
        <h2 className="mt-2 text-3xl font-black text-navy">Требуется авторизация</h2>
        <p className="mt-4 text-slate-600">Чтобы просмотреть профиль, необходимо войти в систему.</p>
      </div>
    )
  }

  const navBtn = (id: Tab, icon: React.ReactNode, label: string) => {
    const active = tab === id
    return (
      <button
        type="button"
        onClick={() => setTab(id)}
        className={
          active
            ? 'flex w-full items-center gap-3 border-l-4 border-sky-300 bg-white/10 px-4 py-3 font-bold'
            : 'flex w-full items-center gap-3 px-4 py-3 font-medium text-slate-300 transition hover:bg-white/10 hover:text-white'
        }
      >
        {icon} {label}
      </button>
    )
  }

  const selectedCountry = findCountry(countryCode)

  const handleSaveName = async (e: React.FormEvent) => {
    e.preventDefault()
    setNameMsg('')
    setNameError('')
    const digits = phoneLocal.replace(/\D/g, '')
    if (digits.length > 0 && digits.length < 7) {
      setNameError('Введите номер телефона без кода страны или очистите поле')
      return
    }
    setNameLoading(true)
    try {
      const updated = await updateProfile({
        name: name.trim(),
        phone: digits ? `${countryCode}${digits}` : null,
      })
      const token = getToken()
      if (token) saveSession(token, updated)
      else saveUser(updated)
      onUserUpdate(updated)
      setNameMsg('Данные сохранены')
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail
        if (typeof detail === 'string') {
          setNameError(detail)
        } else if (Array.isArray(detail)) {
          setNameError(
            detail
              .map((d: { msg?: string }) => d.msg)
              .filter(Boolean)
              .join('; ') || 'Не удалось сохранить данные'
          )
        } else {
          setNameError('Не удалось сохранить данные')
        }
      } else {
        setNameError('Ошибка сети')
      }
    } finally {
      setNameLoading(false)
    }
  }

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setPassMsg('')
    setPassError('')
    if (newPassword !== confirmPassword) {
      setPassError('Новые пароли не совпадают')
      return
    }
    if (newPassword.length < 6) {
      setPassError('Новый пароль не короче 6 символов')
      return
    }
    setPassLoading(true)
    try {
      await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      })
      setPassMsg('Пароль изменён')
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail
        setPassError(typeof detail === 'string' ? detail : 'Не удалось сменить пароль')
      } else {
        setPassError('Ошибка сети')
      }
    } finally {
      setPassLoading(false)
    }
  }

  const handleConnectTelegram = async () => {
    setTgError('')
    setTgMsg('')
    setTgLoading(true)
    try {
      const { url } = await createTelegramLink()
      window.open(url, '_blank', 'noopener,noreferrer')
      setTgPolling(true)
      setTgMsg('Откройте бота в Telegram и нажмите «Start» — статус обновится автоматически.')
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail
        setTgError(typeof detail === 'string' ? detail : 'Не удалось создать ссылку для Telegram')
      } else {
        setTgError('Ошибка сети')
      }
    } finally {
      setTgLoading(false)
    }
  }

  const handleUnlinkTelegram = async () => {
    setTgError('')
    setTgMsg('')
    setTgLoading(true)
    try {
      const updated = await unlinkTelegram()
      saveUser(updated)
      onUserUpdate(updated)
      setTgPolling(false)
      setTgMsg('Telegram отвязан от аккаунта')
    } catch (err) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail
        setTgError(typeof detail === 'string' ? detail : 'Не удалось отвязать Telegram')
      } else {
        setTgError('Ошибка сети')
      }
    } finally {
      setTgLoading(false)
    }
  }

  const handleRefreshTelegramStatus = async () => {
    setTgError('')
    setTgLoading(true)
    try {
      const fresh = await refreshCurrentUser()
      if (fresh?.telegram_id) {
        setTgPolling(false)
        setTgMsg('Telegram подключён')
      } else {
        setTgMsg('Telegram пока не привязан')
      }
    } finally {
      setTgLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl py-8 md:py-12">
      <div className="mb-9">
        <span className="section-eyebrow">Личный кабинет</span>
        <h1 className="section-title">Профиль пользователя</h1>
      </div>
      <div className="flex flex-col gap-8 md:flex-row">
        <aside className="h-fit w-full bg-navy p-4 text-white md:w-64">
          {navBtn('profile', <User size={20} />, 'Личные данные')}
          {navBtn('protocols', <FlaskConical size={20} />, 'Мои протоколы')}
          {navBtn('serviceOrders', <ClipboardList size={20} />, 'Мои заявки')}
          {navBtn('settings', <Settings size={20} />, 'Настройки')}
          <div className="mt-4 border-t border-white/10 pt-4">
            <button
              onClick={onLogout}
              className="flex w-full items-center gap-3 px-4 py-3 font-medium text-red-300 transition hover:bg-white/10"
            >
              <LogOut size={20} /> Выйти
            </button>
          </div>
        </aside>

        <div className="flex-grow space-y-8">
          {tab === 'profile' && (
            <div className="lab-card">
              <h2 className="mb-6 text-2xl font-black text-navy">Личные данные</h2>

              <div className="mb-6 flex items-center gap-6 border-b border-slate-100 pb-6">
                <div className="grid h-20 w-20 place-items-center bg-primary text-2xl font-black text-white">
                  {user.name.charAt(0)}
                </div>
                <div>
                  <h3 className="text-xl font-extrabold text-navy">{user.name}</h3>
                  <p className="mt-1 text-xs font-bold uppercase tracking-wider text-primary">
                    {user.role}
                  </p>
                </div>
              </div>

              <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="bg-[#f3f7f9] p-4">
                  <label className="mb-1 block text-xs font-bold uppercase tracking-wider text-slate-500">
                    Email
                  </label>
                  <p className="font-semibold text-navy">{user.email}</p>
                  <p className="mt-1 text-xs text-slate-400">Email менять нельзя</p>
                </div>
                <div className="bg-[#f3f7f9] p-4">
                  <label className="mb-1 block text-xs font-bold uppercase tracking-wider text-slate-500">
                    Телефон
                  </label>
                  <p className="font-semibold text-navy">{user.phone || '—'}</p>
                </div>
                <div className="bg-[#f3f7f9] p-4">
                  <label className="mb-1 block text-xs font-bold uppercase tracking-wider text-slate-500">
                    ID пользователя
                  </label>
                  <p className="font-semibold text-navy">{user.id}</p>
                </div>
              </div>

              <form onSubmit={handleSaveName} className="max-w-md space-y-4">
                <label className="block text-sm">
                  <span className="lab-label">Имя</span>
                  <input
                    type="text"
                    required
                    minLength={1}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="lab-input"
                  />
                </label>
                <div className="block text-sm">
                  <span className="lab-label">Телефон</span>
                  <div className="flex gap-2">
                    <select
                      value={countryCode}
                      onChange={(e) => setCountryCode(e.target.value)}
                      className="lab-input w-[9.5rem] shrink-0"
                      aria-label="Код страны"
                    >
                      {COUNTRY_CODES.map((c) => (
                        <option key={c.code} value={c.code}>
                          {c.label}
                        </option>
                      ))}
                    </select>
                    <input
                      type="tel"
                      value={phoneLocal}
                      onChange={(e) => setPhoneLocal(e.target.value.replace(/\D/g, ''))}
                      className="lab-input min-w-0 flex-1"
                      placeholder={selectedCountry.placeholder}
                      inputMode="numeric"
                      maxLength={selectedCountry.digits + 2}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-400">
                    Номер без кода страны. Пустое поле убирает телефон из профиля.
                  </p>
                </div>
                {nameError && <p className="text-sm text-red-600">{nameError}</p>}
                {nameMsg && <p className="text-sm text-green-700">{nameMsg}</p>}
                <button type="submit" disabled={nameLoading} className="lab-button-primary">
                  {nameLoading ? 'Сохранение...' : 'Сохранить'}
                </button>
              </form>

              <div className="mt-8 border-t border-slate-100 pt-6">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h3 className="text-lg font-extrabold text-navy">Уведомления в Telegram</h3>
                    <p className="mt-1 text-sm text-slate-500">
                      Получайте готовые PDF-протоколы и уведомления о статусе заявок в Telegram.
                    </p>
                  </div>
                  {user.telegram_id ? (
                    <span className="inline-flex items-center gap-2 rounded-full bg-green-50 px-3 py-1 text-xs font-bold uppercase tracking-wider text-green-700">
                      Подключено
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1 text-xs font-bold uppercase tracking-wider text-slate-600">
                      Не подключено
                    </span>
                  )}
                </div>

                {tgError && <p className="mt-3 text-sm text-red-600">{tgError}</p>}
                {tgMsg && <p className="mt-3 text-sm text-green-700">{tgMsg}</p>}

                <div className="mt-4 flex flex-wrap items-center gap-3">
                  {user.telegram_id ? (
                    <button
                      type="button"
                      onClick={handleUnlinkTelegram}
                      disabled={tgLoading}
                      className="inline-flex items-center gap-2 border border-red-200 bg-red-50 px-4 py-2 text-sm font-semibold text-red-700 transition hover:bg-red-100 disabled:opacity-60"
                    >
                      {tgLoading ? 'Отвязка...' : 'Отвязать'}
                    </button>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={handleConnectTelegram}
                        disabled={tgLoading}
                        className="lab-button-primary gap-2"
                      >
                        <Send size={16} />
                        {tgLoading ? 'Создание ссылки...' : 'Подключить Telegram'}
                      </button>
                      <button
                        type="button"
                        onClick={handleRefreshTelegramStatus}
                        disabled={tgLoading}
                        className="inline-flex items-center gap-2 border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-navy transition hover:bg-slate-50 disabled:opacity-60"
                      >
                        <RefreshCw size={15} className={tgPolling ? 'animate-spin' : ''} />
                        Обновить статус
                      </button>
                    </>
                  )}
                </div>
              </div>
            </div>
          )}

          {tab === 'protocols' && (
            <div className="lab-card">
              <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-black text-navy">Мои протоколы</h2>
                  <p className="mt-2 text-sm text-slate-500">
                    Результаты испытаний, привязанные к вашему аккаунту (режим просмотра).
                  </p>
                </div>
                <Link to="/services" className="lab-button-primary gap-2">
                  <FlaskConical size={17} /> Заказать испытание
                </Link>
              </div>

              {ordersLoading && <p className="text-sm text-slate-500">Загрузка...</p>}
              {ordersError && (
                <p className="border-l-4 border-red-600 bg-red-50 px-4 py-3 text-sm text-red-700">
                  {ordersError}
                </p>
              )}

              {!ordersLoading && !ordersError && orders.length === 0 && (
                <div className="border border-dashed border-slate-200 bg-[#f3f7f9] px-6 py-12 text-center">
                  <Package className="mx-auto text-slate-300" size={40} />
                  <p className="mt-4 font-semibold text-navy">Протоколов пока нет</p>
                  <p className="mt-2 text-sm text-slate-500">
                    Протоколы появятся здесь после проведения испытаний администратором лаборатории.
                  </p>
                </div>
              )}

              {!ordersLoading && orders.length > 0 && (
                <div className="overflow-x-auto border-t-4 border-primary">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-navy text-white">
                      <tr>
                        <th className="px-4 py-3 font-bold">ID</th>
                        <th className="px-4 py-3 font-bold">Тип</th>
                        <th className="px-4 py-3 font-bold">Заявитель</th>
                        <th className="px-4 py-3 font-bold">Класс</th>
                        <th className="px-4 py-3 font-bold">Результат</th>
                        <th className="px-4 py-3 font-bold" />
                      </tr>
                    </thead>
                    <tbody>
                      {orders.map((r) => (
                        <tr key={r.key} className="border-t border-slate-100 hover:bg-primary-light">
                          <td className="px-4 py-3 font-semibold text-navy">{r.id}</td>
                          <td className="px-4 py-3">{r.kind}</td>
                          <td className="px-4 py-3">{r.applicant}</td>
                          <td className="px-4 py-3">{r.concreteClass}</td>
                          <td className="px-4 py-3">{r.summary}</td>
                          <td className="px-4 py-3 text-right">
                            <Link
                              to={r.href}
                              className="font-bold text-primary hover:underline"
                            >
                              Открыть
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="bg-[#f3f7f9] px-4 py-3 text-xs text-slate-500">
                    Записей: {orders.length}
                  </p>
                </div>
              )}
            </div>
          )}

          {tab === 'serviceOrders' && (
            <div className="lab-card">
              <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
                <div>
                  <h2 className="text-2xl font-black text-navy">Мои заявки</h2>
                  <p className="mt-2 text-sm text-slate-500">
                    Заказы услуг по прайсу. Оплата вне сайта — статус обновляет лаборатория.
                  </p>
                </div>
                <Link to="/services" className="lab-button-primary gap-2">
                  <ClipboardList size={17} /> К услугам
                </Link>
              </div>

              {serviceLoading && <p className="text-sm text-slate-500">Загрузка...</p>}
              {serviceError && (
                <p className="border-l-4 border-red-600 bg-red-50 px-4 py-3 text-sm text-red-700">
                  {serviceError}
                </p>
              )}

              {!serviceLoading && !serviceError && serviceOrders.length === 0 && (
                <div className="border border-dashed border-slate-200 bg-[#f3f7f9] px-6 py-12 text-center">
                  <ClipboardList className="mx-auto text-slate-300" size={40} />
                  <p className="mt-4 font-semibold text-navy">Заявок пока нет</p>
                  <p className="mt-2 text-sm text-slate-500">
                    Оформите заказ на странице «Услуги».
                  </p>
                </div>
              )}

              {!serviceLoading && serviceOrders.length > 0 && (
                <div className="overflow-x-auto border-t-4 border-primary">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-navy text-white">
                      <tr>
                        <th className="px-4 py-3 font-bold">№</th>
                        <th className="px-4 py-3 font-bold">Услуга</th>
                        <th className="px-4 py-3 font-bold">Цена</th>
                        <th className="px-4 py-3 font-bold">Кол-во</th>
                        <th className="px-4 py-3 font-bold">Статус</th>
                        <th className="px-4 py-3 font-bold">Оплата</th>
                      </tr>
                    </thead>
                    <tbody>
                      {serviceOrders.map((o) => (
                        <tr key={o.id} className="border-t border-slate-100">
                          <td className="px-4 py-3 font-semibold text-navy">{o.id}</td>
                          <td className="px-4 py-3">{o.service_title}</td>
                          <td className="px-4 py-3">{o.price_label}</td>
                          <td className="px-4 py-3">{o.quantity}</td>
                          <td className="px-4 py-3">
                            {ORDER_STATUS_LABEL[o.status] ?? o.status}
                          </td>
                          <td className="px-4 py-3">
                            {PAYMENT_STATUS_LABEL[o.payment_status] ?? o.payment_status}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {tab === 'settings' && (
            <div className="lab-card">
              <h2 className="mb-2 text-2xl font-black text-navy">Настройки</h2>
              <p className="mb-6 text-sm text-slate-500">
                Смена пароля. Для подтверждения введите текущий пароль.
              </p>
              <form onSubmit={handleChangePassword} className="max-w-md space-y-4">
                <label className="block text-sm">
                  <span className="lab-label">Текущий пароль</span>
                  <PasswordInput
                    required
                    minLength={6}
                    value={currentPassword}
                    onChange={setCurrentPassword}
                    autoComplete="current-password"
                  />
                </label>
                <label className="block text-sm">
                  <span className="lab-label">Новый пароль</span>
                  <PasswordInput
                    required
                    minLength={6}
                    value={newPassword}
                    onChange={setNewPassword}
                    autoComplete="new-password"
                  />
                </label>
                <label className="block text-sm">
                  <span className="lab-label">Повтор нового пароля</span>
                  <PasswordInput
                    required
                    minLength={6}
                    value={confirmPassword}
                    onChange={setConfirmPassword}
                    autoComplete="new-password"
                  />
                </label>
                {passError && <p className="text-sm text-red-600">{passError}</p>}
                {passMsg && <p className="text-sm text-green-700">{passMsg}</p>}
                <button
                  type="submit"
                  disabled={passLoading}
                  className="inline-flex items-center justify-center rounded-md bg-navy px-6 py-3 font-bold text-white transition hover:bg-primary disabled:opacity-60"
                >
                  {passLoading ? 'Сохранение...' : 'Сменить пароль'}
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default Profile
