"""Soil Acidification & Precision Liming Simulator (Class 11 RSBVP Project)."""

import math
import random
import sys
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel, QSlider, QVBoxLayout, QWidget,
)

CROPS = [("Rice (opt pH 6.0, ₹32k/acre)", 6.0, 32000), ("Potato (opt pH 5.6, ₹55k/acre)", 5.6, 55000),
         ("Mustard (opt pH 6.5, ₹28k/acre)", 6.5, 28000), ("Wheat (opt pH 6.5, ₹30k/acre)", 6.5, 30000)]
SOILS = [("Red/Lateritic Sandy Loam (750)", 750), ("Alluvial Loam (1100)", 1100), ("Clay (1600)", 1600)]


def run_simulation(start_ph, urea_kg, rain_mm, buffer_cap, opt_ph, apply_lime, furrow_mode, crop_value=32000):
    """Simulate 5 years of acidification, precision liming, crop yield, and net profit saved."""
    urea_acid = urea_kg * 1.8
    rain_acid = max(0.0, (rain_mm - 800.0) * 0.08)
    delta_ph = (urea_acid + rain_acid) / buffer_cap
    calc_yield = lambda ph: 100.0 * math.exp(-((ph - opt_ph) ** 2) / (2.0 * 1.05 ** 2))

    cur_ph = unlimed_ph = start_ph
    ph_list, unlimed_list, yld_list = [start_ph], [start_ph], [calc_yield(start_ph)]
    total_lime = limed_rev = unlimed_rev = 0.0
    for _ in range(5):
        unlimed_ph = max(4.0, unlimed_ph - delta_ph)
        cur_ph = max(4.0, cur_ph - delta_ph)
        if apply_lime and cur_ph < opt_ph:
            full_lime = (opt_ph - cur_ph) * buffer_cap
            total_lime += full_lime * 0.25 if furrow_mode else full_lime
            cur_ph = opt_ph
        y_l, y_u = calc_yield(cur_ph), calc_yield(unlimed_ph)
        limed_rev += (y_l / 100.0) * crop_value
        unlimed_rev += (y_u / 100.0) * crop_value
        ph_list.append(cur_ph); unlimed_list.append(unlimed_ph); yld_list.append(y_l)

    lime_cost = total_lime * 6.0
    return {"ph": ph_list, "unlimed_ph": unlimed_list, "yields": yld_list,
            "lime_kg": total_lime, "lime_cost": lime_cost, "profit_saved": (limed_rev - lime_cost) - unlimed_rev}


class SoilCanvas(QWidget):
    """2D textured soil cross-section rendered with QPainter."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(250)
        self.year5_ph, self.year5_yield, self.show_lime, self.furrow_mode = 6.0, 100.0, True, False
        self._tex_cache, self._tex_key = None, None
        rng = random.Random(42)
        self.specks = [(rng.random(), rng.random(), rng.uniform(0.7, 2.0), rng.choice((0, 255)), rng.randint(25, 75)) for _ in range(2500)]
        self.flecks = [(rng.random(), rng.random() * 0.65, rng.uniform(2.0, 4.5), rng.uniform(1.0, 2.2), rng.randint(50, 110)) for _ in range(180)]
        self.pebbles = []
        for _ in range(95):
            ny = rng.uniform(0.05, 0.98)
            r = rng.uniform(2.0, 5.0 if ny < 0.45 else (7.0 if ny < 0.80 else 10.5))
            pts = [(math.cos(a) * r * rng.uniform(0.65, 1.15), math.sin(a) * r * rng.uniform(0.55, 0.9)) for a in (k * math.pi / 3.0 for k in range(6))]
            self.pebbles.append((rng.random(), ny, pts, rng.randint(95, 165), rng.randint(110, 175)))
        self.stalks = [(rng.uniform(-3.0, 3.0), rng.uniform(0.86, 1.04)) for _ in range(10)]

    def set_state(self, year5_ph, year5_yield, show_lime, furrow_mode):
        self.year5_ph, self.year5_yield, self.show_lime, self.furrow_mode = year5_ph, year5_yield, show_lime, furrow_mode
        self.update()

    def _topsoil_color(self, ph):
        c1, c2, c3 = (186, 84, 42), (86, 56, 36), (165, 155, 140)
        if ph <= 4.5: return QColor(*c1)
        a, b, t = (c1, c2, (ph - 4.5) / 1.7) if ph <= 6.2 else (c2, c3, min(1.0, (ph - 6.2) / 1.3))
        return QColor(*(int(u + (v - u) * t) for u, v in zip(a, b)))

    def _get_texture(self, w, soil_h, dpr):
        key = (w, soil_h, round(dpr, 2))
        if self._tex_key == key and self._tex_cache is not None: return self._tex_cache
        pix = QPixmap(int(w * dpr), int(soil_h * dpr)); pix.setDevicePixelRatio(dpr); pix.fill(Qt.GlobalColor.transparent)
        tp = QPainter(pix); tp.setRenderHint(QPainter.RenderHint.Antialiasing); tp.setPen(Qt.PenStyle.NoPen)
        for nx, ny, sz, tone, alpha in self.specks:
            tp.setBrush(QColor(tone, tone, tone, alpha)); tp.drawEllipse(QPointF(nx * w, ny * soil_h), sz, sz)
        for nx, ny, rx, ry, alpha in self.flecks:
            tp.setBrush(QColor(35, 22, 12, alpha)); tp.drawEllipse(QPointF(nx * w, ny * soil_h), rx, ry)
        tp.setPen(QPen(QColor(45, 40, 35, 110), 0.7))
        for nx, ny, pts, shade, alpha in self.pebbles:
            tp.setBrush(QColor(shade, shade - 6, shade - 14, alpha))
            tp.drawPolygon(QPolygonF([QPointF(nx * w + dx, ny * soil_h + dy) for dx, dy in pts]))
        tp.end(); self._tex_cache, self._tex_key = pix, key
        return pix

    def paintEvent(self, _event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        sky_h = max(56, int(h * 0.21)); soil_h = h - sky_h
        y_top, y_sub, y_bed = sky_h, sky_h + int(soil_h * 0.45), sky_h + int(soil_h * 0.80)

        p.fillRect(0, 0, w, sky_h, QColor(232, 242, 248))
        p.fillRect(0, y_top, w, y_sub - y_top, self._topsoil_color(self.year5_ph))
        p.fillRect(0, y_sub, w, y_bed - y_sub, QColor(148, 102, 66))
        p.fillRect(0, y_bed, w, h - y_bed, QColor(112, 108, 102))
        p.drawPixmap(0, sky_h, self._get_texture(w, soil_h, self.devicePixelRatioF()))

        xs = [34 + i * ((w - 68) / 9.0) for i in range(10)]
        if self.show_lime:
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(250, 250, 245, 185)); lrng = random.Random(99)
            for i in range(90 if self.furrow_mode else 150):
                lx = (xs[i % 10] + lrng.uniform(-11, 11)) if self.furrow_mode else lrng.uniform(6, w - 6)
                ly = y_top + lrng.uniform(4, (y_sub - y_top) * (0.48 if self.furrow_mode else 0.86))
                p.drawEllipse(QPointF(lx, ly), 1.4, 1.4)

        p.setPen(QPen(QColor(55, 38, 22), 1.5)); p.drawLine(0, y_top, w, y_top)
        yf = max(0.08, self.year5_yield / 100.0)
        for sx, (lean, scale) in zip(xs, self.stalks):
            sh = (sky_h - 24) * yf * scale
            p.setPen(QPen(QColor(42, 138, 52) if yf > 0.45 else QColor(118, 142, 54), 2.0))
            p.drawLine(QPointF(sx, y_top), QPointF(sx + lean, y_top - sh))
            if sh > 13:
                p.drawLine(QPointF(sx + lean * 0.5, y_top - sh * 0.52), QPointF(sx + lean - 7, y_top - sh * 0.76))
                p.drawLine(QPointF(sx + lean * 0.6, y_top - sh * 0.62), QPointF(sx + lean + 7, y_top - sh * 0.84))
            p.setPen(QPen(QColor(230, 215, 185, 190), 1.0))
            rd = max(12.0, (y_sub - y_top) * 0.72 * yf * scale)
            for rx in (-9.0, -2.0, 5.0, 11.0):
                p.drawLine(QPointF(sx, y_top + 1), QPointF(sx + rx, y_top + rd * 0.65))
                p.drawLine(QPointF(sx + rx, y_top + rd * 0.65), QPointF(sx + rx * 1.4, y_top + rd))

        p.setFont(QFont(p.font().family(), 10, QFont.Weight.Bold))
        for txt, ly in [("Topsoil (45%)", y_top + 18), ("Subsoil (35%)", y_sub + 18), ("Weathered Bedrock (20%)", y_bed + 18)]:
            p.setPen(QColor(15, 15, 15, 190)); p.drawText(11, ly + 1, txt)
            p.setPen(QColor(250, 250, 245)); p.drawText(10, ly, txt)
        p.setFont(QFont(p.font().family(), 10)); p.setPen(QColor(20, 20, 20))
        p.drawText(QRectF(w - 255, 4, 245, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "CaCO3 + 2H+ -> Ca2+ + H2O + CO2")
        p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(QColor(160, 160, 160), 1.0)); p.drawRect(0, 0, w - 1, h - 1)


class GraphCanvas(QWidget):
    """5-year scientific plot of Soil pH and Crop Yield % rendered with QPainter."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(250)
        self.data, self.apply_lime = run_simulation(5.8, 120, 1400, 750, 6.0, True, False), True

    def set_data(self, data, apply_lime):
        self.data, self.apply_lime = data, apply_lime; self.update()

    def paintEvent(self, _event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height(); p.fillRect(0, 0, w, h, Qt.GlobalColor.white)
        left, right, top, bottom = 62, 62, 34, 38
        pw, ph = max(50, w - left - right), max(50, h - top - bottom); by = top + ph
        px, py_ph, py_yld = (lambda yr: left + (yr / 5.0) * pw), (lambda v: by - ((v - 4.0) / 3.5) * ph), (lambda v: by - (v / 100.0) * ph)

        p.setFont(QFont(p.font().family(), 9))
        for yr in range(6):
            x = px(yr); p.setPen(QPen(QColor(225, 225, 225), 1.0)); p.drawLine(QPointF(x, top), QPointF(x, by))
            p.setPen(Qt.GlobalColor.black); p.drawLine(QPointF(x, by), QPointF(x, by + 4))
            p.drawText(QRectF(x - 24, by + 6, 48, 16), Qt.AlignmentFlag.AlignCenter, f"Year {yr}")
        for step in range(8):
            val = 4.0 + step * 0.5; y = py_ph(val)
            p.setPen(QPen(QColor(225, 225, 225), 1.0)); p.drawLine(QPointF(left, y), QPointF(left + pw, y))
            p.setPen(Qt.GlobalColor.black); p.drawLine(QPointF(left - 4, y), QPointF(left, y))
            p.drawText(QRectF(20, y - 8, 36, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{val:.1f}")
        for pct in range(0, 101, 25):
            y = py_yld(pct); p.setPen(Qt.GlobalColor.black); p.drawLine(QPointF(left + pw, y), QPointF(left + pw + 4, y))
            p.drawText(QRectF(left + pw + 7, y - 8, 38, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{pct}%")

        p.setPen(QPen(Qt.GlobalColor.black, 1.2))
        p.drawLine(QPointF(left, top), QPointF(left, by)); p.drawLine(QPointF(left, by), QPointF(left + pw, by)); p.drawLine(QPointF(left + pw, top), QPointF(left + pw, by))
        for x_pos, color, title in [(15, QColor(180, 30, 30), "Soil pH (4.0–7.5)"), (w - 14, QColor(25, 130, 50), "Crop Yield (0–100%)")]:
            p.save(); p.translate(x_pos, top + ph / 2); p.rotate(-90); p.setPen(color)
            p.drawText(QRectF(-70, -8, 140, 16), Qt.AlignmentFlag.AlignCenter, title); p.restore()

        p.save(); p.setClipRect(QRectF(left - 4, top - 4, pw + 8, ph + 8))
        series = ([("unlimed_ph", py_ph, QPen(QColor(175, 175, 175), 1.8), None)] if self.apply_lime else []) + [
            ("ph", py_ph, QPen(QColor(200, 35, 35), 2.2), QColor(200, 35, 35)),
            ("yields", py_yld, QPen(QColor(30, 145, 60), 2.2, Qt.PenStyle.DashLine), QColor(30, 145, 60)),
        ]
        for key, y_fn, pen, dot in series:
            pts = [QPointF(px(i), y_fn(v)) for i, v in enumerate(self.data[key])]
            p.setPen(pen)
            for a, b in zip(pts, pts[1:]): p.drawLine(a, b)
            if dot:
                p.setBrush(dot)
                for pt in pts: p.drawEllipse(pt, 3.0, 3.0)
        p.restore()

        lx = left + 4
        legend = [("Soil pH", QColor(200, 35, 35), Qt.PenStyle.SolidLine), ("Crop Yield (%)", QColor(30, 145, 60), Qt.PenStyle.DashLine)]
        if self.apply_lime: legend.append(("Unlimed pH (ghost)", QColor(165, 165, 165), Qt.PenStyle.SolidLine))
        for label, color, style in legend:
            p.setPen(QPen(color, 2.2, style)); p.drawLine(QPointF(lx, 17), QPointF(lx + 20, 17))
            p.setPen(Qt.GlobalColor.black); p.drawText(QRectF(lx + 25, 8, 130, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
            lx += 140 if "ghost" in label else 118
        p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(QColor(160, 160, 160), 1.0)); p.drawRect(0, 0, w - 1, h - 1)


class SoilLimingApp(QWidget):
    """Main window combining barebones PyQt6 controls with soil and graph canvases."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Soil Acidification & Precision Liming Simulator"); self.resize(980, 640)
        left_panel = QWidget(); left_panel.setFixedWidth(280)
        left_layout = QVBoxLayout(left_panel); left_layout.setContentsMargins(0, 0, 0, 0)

        param_box = QGroupBox("Field and Climate Parameters"); param_layout = QVBoxLayout(param_box)
        self.crop_combo, self.soil_combo = QComboBox(), QComboBox()
        for label, opt_ph, val in CROPS: self.crop_combo.addItem(label, (opt_ph, val))
        for label, cap in SOILS: self.soil_combo.addItem(label, cap)
        param_layout.addWidget(QLabel("Crop (Optimum pH, Value):")); param_layout.addWidget(self.crop_combo)
        param_layout.addWidget(QLabel("Soil Type (Buffer Capacity):")); param_layout.addWidget(self.soil_combo)

        def make_slider(lo, hi, val):
            lbl, sld = QLabel(), QSlider(Qt.Orientation.Horizontal); sld.setRange(lo, hi); sld.setValue(val)
            param_layout.addWidget(lbl); param_layout.addWidget(sld)
            return lbl, sld

        self.ph_label, self.ph_slider = make_slider(45, 72, 58)
        self.urea_label, self.urea_slider = make_slider(0, 250, 120)
        self.rain_label, self.rain_slider = make_slider(500, 2500, 1400)

        lime_box = QGroupBox("Precision Liming Controls"); lime_layout = QVBoxLayout(lime_box)
        self.lime_cb = QCheckBox("Apply Precision Lime (CaCO3)"); self.lime_cb.setChecked(True)
        self.furrow_cb = QCheckBox("Use ICAR Furrow Liming\n(25% root-zone dose)")
        lime_layout.addWidget(self.lime_cb); lime_layout.addWidget(self.furrow_cb)

        readout_box = QGroupBox("5-Year Simulation Readout"); self.readout_label = QLabel()
        self.readout_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        QVBoxLayout(readout_box).addWidget(self.readout_label)
        left_layout.addWidget(param_box); left_layout.addWidget(lime_box); left_layout.addWidget(readout_box); left_layout.addStretch()

        self.soil_canvas, self.graph_canvas = SoilCanvas(), GraphCanvas()
        right_layout = QVBoxLayout(); right_layout.addWidget(self.soil_canvas, 1); right_layout.addWidget(self.graph_canvas, 1)
        root = QHBoxLayout(self); root.addWidget(left_panel); root.addLayout(right_layout, 1)

        for sig in (self.crop_combo.currentIndexChanged, self.soil_combo.currentIndexChanged,
                    self.ph_slider.valueChanged, self.urea_slider.valueChanged,
                    self.rain_slider.valueChanged, self.lime_cb.toggled, self.furrow_cb.toggled):
            sig.connect(self.update_simulation)
        self.update_simulation()

    def update_simulation(self):
        start_ph, urea_kg, rain_mm = self.ph_slider.value() / 10.0, self.urea_slider.value(), self.rain_slider.value()
        opt_ph, crop_val = self.crop_combo.currentData()
        apply_lime, furrow_mode = self.lime_cb.isChecked(), self.furrow_cb.isChecked()
        self.furrow_cb.setEnabled(apply_lime)
        self.ph_label.setText(f"Initial pH: {start_ph:.1f}")
        self.urea_label.setText(f"Annual Urea: {urea_kg} kg/acre")
        self.rain_label.setText(f"Monsoon Rainfall: {rain_mm} mm")

        res = run_simulation(start_ph, urea_kg, rain_mm, self.soil_combo.currentData(), opt_ph, apply_lime, furrow_mode, crop_val)
        y5_ph, y5_yld = res["ph"][-1], res["yields"][-1]
        sign = "-" if res["profit_saved"] < 0 else ""
        self.readout_label.setText(
            f"Year-5 pH: {y5_ph:.2f}\nYear-5 Yield %: {y5_yld:.1f}%\n"
            f"Lime Required: {res['lime_kg']:,.0f} kg/acre\nLime Cost (₹6/kg): ₹{res['lime_cost']:,.0f}\n"
            f"Net 5-Year Profit Saved: {sign}₹{abs(res['profit_saved']):,.0f}/acre"
        )
        self.soil_canvas.set_state(y5_ph, y5_yld, apply_lime and res["lime_kg"] > 0, furrow_mode)
        self.graph_canvas.set_data(res, apply_lime)


if __name__ == "__main__":
    app = QApplication(sys.argv); win = SoilLimingApp(); win.show(); sys.exit(app.exec())
