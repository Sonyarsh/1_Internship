"""
Генерация PDF-протоколов в структуре, близкой к бланкам испытательных центров
(шапка, реквизиты объекта, программа, условия, результаты, заключение, подписи).
Учебный макет лаборатории «БетонЛаб» — без копирования чужого бренда/аккредитации.
"""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

from fpdf import FPDF

FONT_REGULAR = Path(r"C:\Windows\Fonts\arial.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")

KIND_META = {
    "compression": {
        "title": "ПРОТОКОЛ ИСПЫТАНИЙ",
        "subtitle": "Прочность бетона на сжатие",
        "gost": "ГОСТ 10180-2012",
        "indicator": "Прочность бетона на сжатие",
        "clause": "п. 7.2",
        "code": "Б-1",
    },
    "frost": {
        "title": "ПРОТОКОЛ ИСПЫТАНИЙ",
        "subtitle": "Морозостойкость бетона",
        "gost": "ГОСТ 10060-2012",
        "indicator": "Марка бетона по морозостойкости",
        "clause": "методы базовые / ускоренные",
        "code": "Б-1",
    },
    "waterproof": {
        "title": "ПРОТОКОЛ ИСПЫТАНИЙ",
        "subtitle": "Водонепроницаемость бетона",
        "gost": "ГОСТ 12730.5-2018",
        "indicator": "Марка бетона по водонепроницаемости",
        "clause": "п. 4 (метод мокрого пятна)",
        "code": "Б-1",
    },
    "core": {
        "title": "ПРОТОКОЛ ИСПЫТАНИЙ",
        "subtitle": "Прочность образцов из конструкций",
        "gost": "ГОСТ 28570-2019",
        "indicator": "Прочность бетона на сжатие (образцы из конструкций)",
        "clause": "расчёты R, Rср",
        "code": "Б-1",
    },
}


def _fmt(value: Any, digits: int = 2) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "да" if value else "нет"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    text = str(value).strip()
    return text


def _today_ru() -> str:
    months = (
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    )
    d = date.today()
    return f"{d.day} {months[d.month - 1]} {d.year} г."


class ProtocolPdf(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_margins(14, 12, 14)
        self.set_auto_page_break(auto=True, margin=16)
        if FONT_REGULAR.exists() and FONT_BOLD.exists():
            self.add_font("Lab", "", str(FONT_REGULAR))
            self.add_font("Lab", "B", str(FONT_BOLD))
            self.font_family = "Lab"
        else:
            self.font_family = "Helvetica"

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(self.font_family, "", 7)
        self.set_text_color(100, 100, 100)
        self.cell(
            0,
            5,
            f"Стр. {self.page_no()}/{{nb}} · Учебный протокол БетонЛаб · не является официальным бланком аккредитованной лаборатории",
            align="C",
        )

    def _font(self, style: str = "", size: float = 9) -> None:
        self.set_font(self.font_family, style, size)
        self.set_text_color(20, 20, 20)

    def heading_block(self, meta: dict[str, str]) -> None:
        self._font("B", 9)
        self.multi_cell(self.epw, 4.5, "ИСПЫТАТЕЛЬНАЯ ЛАБОРАТОРИЯ «БЕТОНЛАБ»", align="C")
        self._font("", 8)
        self.multi_cell(
            self.epw,
            4,
            "Учебный проект · г. Минск · испытания бетона: прочность и долговечность",
            align="C",
        )
        self.ln(2)
        self._font("B", 13)
        self.multi_cell(self.epw, 6, meta["title"], align="C")
        self._font("B", 10)
        self.multi_cell(self.epw, 5, meta["subtitle"], align="C")
        self.ln(1)

        # Аккредитация (макет) + УТВЕРЖДАЮ
        left_w = self.epw * 0.58
        right_w = self.epw - left_w
        y0 = self.get_y()
        self.set_xy(self.l_margin, y0)
        self._font("", 7)
        self.multi_cell(
            left_w - 2,
            3.4,
            "Аккредитация (учебный макет): соответствие ГОСТ ISO/IEC 17025.\n"
            "Уникальный регистрационный номер в реестре НСА № BY/112 02.01.0000.\n"
            "Адрес: 220004, г. Минск, ул. Строителей, 28\n"
            "Тел.: +375 44 777 88 99 · e-mail: betonlab@gmail.com",
        )
        y_left = self.get_y()
        self.set_xy(self.l_margin + left_w, y0)
        self._font("B", 8)
        self.multi_cell(right_w, 3.6, "УТВЕРЖДАЮ", align="C")
        self.set_x(self.l_margin + left_w)
        self._font("", 7)
        self.multi_cell(
            right_w,
            3.3,
            "Начальник испытательной лаборатории\n«БетонЛаб»\n\n"
            "\n"
            f"«{_today_ru()}»\n"
            "Протокол в 2 экземплярах",
            align="C",
        )
        y_right = self.get_y()
        self.set_y(max(y_left, y_right) + 2)

    def _text_height(self, width: float, text: str, line_h: float) -> float:
        text = text if text else " "
        lines = self.multi_cell(
            width,
            line_h,
            text,
            border=0,
            dry_run=True,
            output="LINES",
        )
        return max(line_h * max(len(lines), 1) + 2, line_h + 2)

    def _reset_x(self) -> None:
        """После multi_cell курсор часто остаётся справа — вернуть к левому полю."""
        self.set_x(self.l_margin)

    def _draw_cell(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str,
        line_h: float = 3.6,
        bold: bool = False,
    ) -> None:
        self.rect(x, y, w, h)
        self._font("B" if bold else "", 7 if line_h < 4 else 8)
        self.set_xy(x + 0.8, y + 1)
        if text:
            self.multi_cell(w - 1.6, line_h, text, border=0)
        self.set_xy(x + w, y)

    def kv_table(self, rows: list[tuple[str, str]], col1: float = 62) -> None:
        self.set_draw_color(60, 60, 60)
        self.set_line_width(0.2)
        col2 = self.epw - col1
        line_h = 3.8
        for label, value in rows:
            x = self.l_margin
            y = self.get_y()
            self._font("B", 8)
            h1 = self._text_height(col1 - 1.6, label, line_h)
            self._font("", 8)
            h2 = self._text_height(col2 - 1.6, value or " ", line_h)
            h = max(h1, h2)
            if y + h > self.page_break_trigger:
                self.add_page()
                y = self.get_y()
            self._draw_cell(x, y, col1, h, label, line_h, bold=True)
            self._draw_cell(x + col1, y, col2, h, value or "", line_h, bold=False)
            self.set_xy(self.l_margin, y + h)
        self._reset_x()

    def section(self, title: str) -> None:
        self._reset_x()
        self.ln(2)
        self._font("B", 10)
        self.multi_cell(self.epw, 5, title)
        self._reset_x()
        self.ln(0.5)

    def para(self, text: str, size: float = 8) -> None:
        self._reset_x()
        self._font("", size)
        self.multi_cell(self.epw, 4, text)
        self._reset_x()

    def simple_table(self, headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
        self.set_draw_color(60, 60, 60)
        self.set_line_width(0.2)
        line_h = 3.5
        x0 = self.l_margin
        self._reset_x()

        def row_height(cells: list[str], bold: bool) -> float:
            self._font("B" if bold else "", 7)
            return max(
                self._text_height(w - 1.6, cell, line_h) for cell, w in zip(cells, widths)
            )

        # header
        y = self.get_y()
        h = row_height(headers, True)
        x = x0
        for cell, w in zip(headers, widths):
            self._draw_cell(x, y, w, h, cell, line_h, bold=True)
            x += w
        self.set_xy(self.l_margin, y + h)

        for row in rows:
            y = self.get_y()
            h = row_height(row, False)
            if y + h > self.page_break_trigger:
                self.add_page()
                y = self.get_y()
            x = x0
            for cell, w in zip(row, widths):
                self._draw_cell(x, y, w, h, cell, line_h, bold=False)
                x += w
            self.set_xy(self.l_margin, y + h)
        self._reset_x()


def build_protocol_pdf(kind: str, item: Any, user_name: str, user_email: str) -> bytes:
    if kind not in KIND_META:
        raise ValueError(f"Неизвестный тип протокола: {kind}")

    meta = KIND_META[kind]
    pdf = ProtocolPdf()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.heading_block(meta)

    # Регистрация
    pdf.kv_table(
        [
            (f"№ регистрации: {item.id} {meta['code']}", _today_ru()),
        ],
        col1=pdf.epw * 0.55,
    )
    pdf.ln(1)

    # Реквизиты объекта (как в бланке БелНИИС)
    object_rows = _object_rows(kind, item, meta)
    pdf.section("Реквизиты объекта испытаний")
    pdf.kv_table(object_rows)

    # 1 Введение
    applicant = _fmt(getattr(item, "applicant_info", None))
    pdf.section("1 Введение")
    pdf.para(
        "1.1 Работа выполнена испытательной лабораторией «БетонЛаб» "
        f"по обращению заказчика (заявителя): {applicant}."
    )
    if getattr(item, "service_order_id", None):
        pdf.para(f"Основание: заявка на услугу № {item.service_order_id} (личный кабинет).")
    else:
        pdf.para("Основание: протокол сформирован в системе без привязки к заявке на услугу.")
    pdf.para("1.2 Программа испытаний приведена в таблице 1.")
    pdf.para("Таблица 1 — Программа испытаний", size=8)
    pdf.simple_table(
        ["Наименование показателя", "ТНПА на метод, пункт"],
        [[meta["indicator"], f"{meta['gost']}, {meta['clause']}"]],
        [pdf.epw * 0.45, pdf.epw * 0.55],
    )

    # 2 Условия
    pdf.section("2 Условия проведения испытаний")
    pdf.para(f"2.1 Дата оформления протокола: {_today_ru()}.")
    pdf.para(
        "2.2 Условия в помещении лаборатории (учебный макет): "
        "температура 20±2 °C; относительная влажность 55–65 % "
        "(фактические показания приборов в учебном стенде не фиксируются)."
    )
    pdf.para(
        "2.3 Испытания выполнены по методике указанного ТНПА. "
        "Перечень средств измерений в полном объёме бланка аккредитованного центра "
        "в учебном проекте не воспроизводится."
    )

    # 3 Результаты
    pdf.section("3 Результаты испытаний")
    pdf.para("3.1 Результаты приведены в таблице 2.")
    pdf.para(
        "3.2 Результаты испытаний распространяются только на испытанные образцы, "
        "предоставленные Заявителем."
    )
    pdf.para("Таблица 2 — Результаты", size=8)
    result_headers, result_rows, result_widths = _result_table(kind, item, pdf.epw)
    pdf.simple_table(result_headers, result_rows, result_widths)

    # 4 Заключение
    pdf.section("4 Заключение о результатах испытаний")
    conclusion = getattr(item, "conclusion", None)
    if conclusion:
        pdf.para(f"4.1 {conclusion}")
    else:
        pdf.para(_default_conclusion(kind, item))
    pdf.para(
        "4.2 Заключение носит учебный характер. Для официального применения "
        "требуется бланк аккредитованной лаборатории с печатями и подписями."
    )

    # Подписи лаборатории; заказчик = только поле «Заявитель»
    pdf.ln(3)
    pdf.para(
        f"Протокол оформлен в 2 экземплярах и направлен: заказчику ({applicant}) — 1 экз.; "
        "в архив лаборатории «БетонЛаб» — 1 экз.",
        size=8,
    )
    pdf.para("Ответственный исполнитель (сотрудник лаборатории):", size=8)
    pdf.simple_table(
        ["Должность", "Подпись", "Инициалы, фамилия"],
        [["Инженер лаборатории", "", ""]],
        [pdf.epw * 0.4, pdf.epw * 0.25, pdf.epw * 0.35],
    )
    pdf.ln(2)
    pdf.para("Протокол проверил:", size=8)
    pdf.simple_table(
        ["Должность", "Подпись", "Инициалы, фамилия"],
        [["Начальник лаборатории", "", ""]],
        [pdf.epw * 0.4, pdf.epw * 0.25, pdf.epw * 0.35],
    )

    pdf.ln(3)
    pdf.para(
        "Протокол действителен только с оригинальными печатями и подписями "
        "(в учебном макете печати отсутствуют). "
        "Перепечатка не в полном объёме — только с разрешения лаборатории. "
        "Лаборатория не несёт ответственности за сведения, предоставленные Заявителем.",
        size=7,
    )
    pdf._font("B", 8)
    pdf.multi_cell(pdf.epw, 4, "Конец протокола", align="C")

    out = BytesIO()
    pdf.output(out)
    return out.getvalue()


def _object_rows(kind: str, item: Any, meta: dict[str, str]) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = [
        ("Наименование объекта испытаний", _fmt(getattr(item, "product_id", None))),
        ("Заявитель (заказчик)", _fmt(getattr(item, "applicant_info", None))),
        ("Изготовитель / организация", _fmt(getattr(item, "manufacturer_info", None))),
        ("Класс бетона", _fmt(getattr(item, "concrete_class", None))),
        ("Обозначение ТНПА на методы испытаний", meta["gost"]),
    ]
    if kind == "compression":
        rows.extend(
            [
                (
                    "Количество / идентификация образцов",
                    f"партия {item.batch_N}, образец {item.sample_N}, серия {item.series_N}",
                ),
                (
                    "Сведения об образцах",
                    f"Образцы-кубы; aср={_fmt(item.a_avg)} мм, bср={_fmt(item.b_avg)} мм, "
                    f"hср={_fmt(item.h_avg)} мм",
                ),
            ]
        )
    elif kind == "frost":
        rows.extend(
            [
                (
                    "Сведения об образцах",
                    f"Кубы {item.sample_size_mm} мм; метод {item.method}; среда {item.exposure}; "
                    f"циклов {item.cycles_done}; проектная марка F{item.project_mark}",
                ),
            ]
        )
    elif kind == "waterproof":
        mode = getattr(item, "mode", "")
        mode_ru = (
            "контроль проектной марки"
            if mode == "check_project"
            else "определение марки"
        )
        rows.extend(
            [
                (
                    "Сведения об образцах",
                    f"6 образцов, высота {item.sample_height_mm} мм; режим: {mode_ru}; "
                    f"проектная марка {item.project_mark or ''}".strip(),
                ),
            ]
        )
    else:
        rows.extend(
            [
                ("Конструкция / объект контроля", _fmt(getattr(item, "structure_name", None))),
                (
                    "Сведения об образцах",
                    f"Число образцов: {_fmt(item.samples_count)}; "
                    f"отбор: {_fmt(getattr(item, 'sampling_note', None))}",
                ),
            ]
        )
    tnpa_obj = getattr(item, "tnpa", None)
    if tnpa_obj:
        rows.insert(1, ("Обозначение ТНПА на объект / методику", _fmt(tnpa_obj)))
    return rows


def _result_table(
    kind: str, item: Any, epw: float
) -> tuple[list[str], list[list[str]], list[float]]:
    if kind == "compression":
        headers = ["Показатель", "Фактическое значение"]
        rows = [
            ["Площадь рабочей поверхности A", _fmt(item.working_area_a)],
            ["Объём V", _fmt(item.volume_v)],
            ["Плотность", _fmt(item.density_avg)],
            ["Разрушающая нагрузка F", _fmt(item.max_force_f)],
            ["Коэффициент α", _fmt(item.scale_factor_alpha)],
            ["Прочность fc, МПа", _fmt(item.fc_cube_batch_i_sample_j_series_k)],
            ["Осмотр после испытания", _fmt(getattr(item, "visual_inspection_broken", None))],
            ["Схема разрушения", _fmt(getattr(item, "destruction_scheme", None))],
        ]
        return headers, rows, [epw * 0.45, epw * 0.55]

    if kind == "frost":
        headers = ["Показатель", "Фактическое значение", "Примечание"]
        rows = [
            ["Xср контрольных, МПа", _fmt(item.x_cp_control), ""],
            ["Xср основных, МПа", _fmt(item.x_cp_main), ""],
            ["0,9 Xmin контрольных", _fmt(item.limit_09), ""],
            ["Снижение прочности, %", _fmt(item.strength_drop_pct), ""],
            ["Потеря массы, %", _fmt(item.mass_loss_pct), "не более 2 % (типовой критерий)"],
            ["Достигнутая марка", _fmt(item.achieved_mark), f"проект F{item.project_mark}"],
            ["Проект выполнен", _fmt(item.project_mark_met), ""],
        ]
        return headers, rows, [epw * 0.34, epw * 0.28, epw * 0.38]

    if kind == "waterproof":
        headers = ["Показатель", "Значение"]
        rows = [
            ["Давление серии, МПа", _fmt(item.series_pressure_mpa)],
            ["Марка W", _fmt(item.achieved_mark)],
            ["Выдержка ступени, ч", _fmt(item.hold_hours)],
            ["Проект выполнен", _fmt(item.project_mark_met)],
        ]
        diameters = list(getattr(item, "sample_diameters_mm", None) or [])
        pressures = list(getattr(item, "sample_dry_pressures_mpa", None) or [])
        for i, p in enumerate(pressures):
            d = diameters[i] if i < len(diameters) else ""
            rows.append([f"Образец {i + 1}: диаметр / давление без фильтрации", f"{_fmt(d)} мм / {_fmt(p)} МПа"])
        return headers, rows, [epw * 0.55, epw * 0.45]

    # core
    headers = ["№", "Форма / размеры", "F, кН", "R, МПа"]
    rows: list[list[str]] = []
    samples = list(getattr(item, "samples", None) or [])
    results = list(getattr(item, "sample_results", None) or [])
    for i, sample in enumerate(samples):
        if not isinstance(sample, dict):
            sample = {}
        res = results[i] if i < len(results) and isinstance(results[i], dict) else {}
        shape = sample.get("shape", "")
        if shape == "cube":
            size = f"куб a={sample.get('edge_mm', '')} мм"
        else:
            size = f"цил. d={sample.get('diameter_mm', '')} h={sample.get('height_mm', '')} мм"
        rows.append(
            [
                str(i + 1),
                size,
                _fmt(sample.get("force_kn")),
                _fmt(res.get("r_mpa")),
            ]
        )
    rows.append(["", "Средняя прочность серии Rср, МПа", "", _fmt(item.series_strength_mpa)])
    return headers, rows, [epw * 0.1, epw * 0.45, epw * 0.2, epw * 0.25]


def _default_conclusion(kind: str, item: Any) -> str:
    if kind == "compression":
        return (
            f"4.1 Фактическая прочность на сжатие fc = "
            f"{_fmt(item.fc_cube_batch_i_sample_j_series_k)} МПа "
            f"(класс {_fmt(item.concrete_class)}) по ГОСТ 10180-2012."
        )
    if kind == "frost":
        return (
            f"4.1 По результатам испытания достигнута марка "
            f"{_fmt(item.achieved_mark)}; проектная F{item.project_mark}; "
            f"соответствие проекту: {_fmt(item.project_mark_met)}."
        )
    if kind == "waterproof":
        return (
            f"4.1 Марка по водонепроницаемости: {_fmt(item.achieved_mark)}; "
            f"давление серии {_fmt(item.series_pressure_mpa)} МПа."
        )
    return (
        f"4.1 Средняя прочность серии образцов из конструкций Rср = "
        f"{_fmt(item.series_strength_mpa)} МПа по ГОСТ 28570-2019."
    )
