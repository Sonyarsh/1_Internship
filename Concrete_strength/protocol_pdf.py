"""Генерация PDF-протоколов испытаний (fpdf2)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from fpdf import FPDF

FONT_REGULAR = Path(r"C:\Windows\Fonts\arial.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\arialbd.ttf")

KIND_META = {
    "compression": ("Протокол испытания на сжатие", "ГОСТ 10180"),
    "frost": ("Протокол испытания на морозостойкость", "ГОСТ 10060-2012"),
    "waterproof": ("Протокол испытания на водонепроницаемость", "ГОСТ 12730.5-2018"),
    "core": ("Протокол сжатия образцов из конструкций", "ГОСТ 28570-2019"),
}


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "да" if value else "нет"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


class ProtocolPdf(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_margins(18, 16, 18)
        self.set_auto_page_break(auto=True, margin=18)
        if FONT_REGULAR.exists() and FONT_BOLD.exists():
            self.add_font("Lab", "", str(FONT_REGULAR))
            self.add_font("Lab", "B", str(FONT_BOLD))
            self.font_family = "Lab"
        else:
            self.font_family = "Helvetica"

    def header(self) -> None:
        self.set_font(self.font_family, "B", 11)
        self.set_text_color(0, 61, 93)
        self.cell(0, 6, "БетонЛаб — испытательная лаборатория", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(0, 120, 173)
        self.set_line_width(0.4)
        self.line(18, self.get_y() + 1, 192, self.get_y() + 1)
        self.ln(6)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font(self.font_family, "", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, f"Стр. {self.page_no()}/{{nb}} · учебный протокол БетонЛаб", align="C")

    def title_block(self, title: str, gost: str, protocol_id: int) -> None:
        self.set_font(self.font_family, "B", 15)
        self.set_text_color(0, 42, 67)
        self.multi_cell(self.epw, 8, title)
        self.set_font(self.font_family, "", 10)
        self.set_text_color(80, 80, 80)
        self.cell(0, 6, f"{gost} · протокол № {protocol_id}", new_x="LMARGIN", new_y="NEXT")
        self.ln(3)

    def section(self, name: str) -> None:
        self.ln(2)
        self.set_font(self.font_family, "B", 11)
        self.set_text_color(0, 120, 173)
        self.cell(0, 7, name, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(30, 30, 30)

    def kv(self, label: str, value: Any) -> None:
        self.set_font(self.font_family, "B", 9)
        self.cell(62, 6, label)
        self.set_font(self.font_family, "", 9)
        self.multi_cell(self.epw - 62, 6, _fmt(value))

    def paragraph(self, text: str) -> None:
        self.set_font(self.font_family, "", 9)
        self.multi_cell(self.epw, 5, text)


def build_protocol_pdf(kind: str, item: Any, user_name: str, user_email: str) -> bytes:
    if kind not in KIND_META:
        raise ValueError(f"Неизвестный тип протокола: {kind}")

    title, gost = KIND_META[kind]
    pdf = ProtocolPdf()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.title_block(title, gost, item.id)

    pdf.section("Общие сведения")
    pdf.kv("Заявитель", getattr(item, "applicant_info", None))
    pdf.kv("Изготовитель / лаборатория", getattr(item, "manufacturer_info", None))
    pdf.kv("Продукция", getattr(item, "product_id", None))
    pdf.kv("Класс бетона", getattr(item, "concrete_class", None))
    pdf.kv("ТНПА", getattr(item, "tnpa", None))
    if getattr(item, "service_order_id", None):
        pdf.kv("Заявка на услугу", f"№ {item.service_order_id}")
    pdf.kv("Оператор", f"{user_name} <{user_email}>")

    if kind == "compression":
        _fill_compression(pdf, item)
    elif kind == "frost":
        _fill_frost(pdf, item)
    elif kind == "waterproof":
        _fill_waterproof(pdf, item)
    else:
        _fill_core(pdf, item)

    conclusion = getattr(item, "conclusion", None)
    if conclusion:
        pdf.section("Заключение")
        pdf.paragraph(str(conclusion))

    pdf.ln(6)
    pdf.set_font(pdf.font_family, "", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.paragraph(
        "Документ сформирован автоматически в системе БетонЛаб. "
        "Для официального использования замените макет на бланк лаборатории."
    )

    out = BytesIO()
    pdf.output(out)
    return out.getvalue()


def _fill_compression(pdf: ProtocolPdf, item: Any) -> None:
    pdf.section("Идентификация пробы")
    pdf.kv("Партия / образец / серия", f"{item.batch_N} / {item.sample_N} / {item.series_N}")
    pdf.kv("Дефекты до испытания", getattr(item, "visual_inspection_defects", None) or "—")

    pdf.section("Геометрия и расчёт")
    pdf.kv("a ср., мм", item.a_avg)
    pdf.kv("b ср., мм", item.b_avg)
    pdf.kv("h ср., мм", item.h_avg)
    pdf.kv("Площадь A", item.working_area_a)
    pdf.kv("Объём V", item.volume_v)
    pdf.kv("Плотность", item.density_avg)
    pdf.kv("Сила F", item.max_force_f)
    pdf.kv("Коэффициент α", item.scale_factor_alpha)
    pdf.kv("fc, МПа", item.fc_cube_batch_i_sample_j_series_k)

    pdf.section("После испытания")
    pdf.kv("Осмотр", getattr(item, "visual_inspection_broken", None) or "—")
    pdf.kv("Схема разрушения", getattr(item, "destruction_scheme", None) or "—")


def _fill_frost(pdf: ProtocolPdf, item: Any) -> None:
    pdf.section("Условия испытания")
    pdf.kv("Метод", item.method)
    pdf.kv("Среда", item.exposure)
    pdf.kv("Размер образца, мм", item.sample_size_mm)
    pdf.kv("Лёгкий бетон", item.lightweight)
    pdf.kv("Проектная марка F", item.project_mark)
    pdf.kv("Циклов выполнено", item.cycles_done)
    pdf.kv("Заморозка", f"{item.freeze_temp_c} °C / {item.freeze_hours} ч")
    pdf.kv("Оттаивание", f"{item.thaw_temp_c} °C / {item.thaw_hours} ч")

    pdf.section("Результаты")
    pdf.kv("Xср контрольных, МПа", item.x_cp_control)
    pdf.kv("Xср основных, МПа", item.x_cp_main)
    pdf.kv("0,9 Xmin контрольных", item.limit_09)
    pdf.kv("Снижение прочности, %", item.strength_drop_pct)
    pdf.kv("Потеря массы, %", item.mass_loss_pct)
    pdf.kv("Достигнутая марка", item.achieved_mark)
    pdf.kv("Проект выполнен", item.project_mark_met)


def _fill_waterproof(pdf: ProtocolPdf, item: Any) -> None:
    pdf.section("Параметры метода")
    pdf.kv("Общие требования", getattr(item, "general_tnpa", None))
    mode = getattr(item, "mode", None)
    mode_label = (
        "Контроль проектной марки"
        if mode == "check_project"
        else "Определение марки"
    )
    pdf.kv("Режим", mode_label)
    pdf.kv("Высота образца, мм", item.sample_height_mm)
    pdf.kv("Выдержка ступени, ч", item.hold_hours)
    pdf.kv("Проектная марка", item.project_mark)

    pdf.section("Образцы (давление без фильтрации)")
    diameters = list(getattr(item, "sample_diameters_mm", None) or [])
    pressures = list(getattr(item, "sample_dry_pressures_mpa", None) or [])
    for i, pressure in enumerate(pressures):
        d = diameters[i] if i < len(diameters) else "—"
        pdf.kv(f"Образец {i + 1}", f"d={_fmt(d)} мм · P={_fmt(pressure)} МПа")

    pdf.section("Итог")
    pdf.kv("Давление серии, МПа", item.series_pressure_mpa)
    pdf.kv("Марка W", item.achieved_mark)
    pdf.kv("Проект выполнен", item.project_mark_met)


def _fill_core(pdf: ProtocolPdf, item: Any) -> None:
    pdf.section("Объект контроля")
    pdf.kv("Конструкция", item.structure_name)
    pdf.kv("Отбор проб", getattr(item, "sampling_note", None) or "—")
    pdf.kv("Число образцов", item.samples_count)

    samples = list(getattr(item, "samples", None) or [])
    results = list(getattr(item, "sample_results", None) or [])
    pdf.section("Образцы")
    for i, sample in enumerate(samples):
        res = results[i] if i < len(results) else {}
        if not isinstance(sample, dict):
            sample = dict(sample) if hasattr(sample, "__dict__") else {}
        if not isinstance(res, dict):
            res = {}
        shape = sample.get("shape", "—")
        if shape == "cube":
            size = f"ребро {sample.get('edge_mm', '—')} мм"
        else:
            size = (
                f"d={sample.get('diameter_mm', '—')} мм, "
                f"h={sample.get('height_mm', '—')} мм"
            )
        pdf.kv(
            f"№{i + 1} ({shape})",
            (
                f"{size}; F={_fmt(sample.get('force_kn'))} кН; "
                f"R={_fmt(res.get('r_mpa'))} МПа"
            ),
        )

    pdf.section("Итог")
    pdf.kv("Средняя прочность серии Rср, МПа", item.series_strength_mpa)
