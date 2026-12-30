# Copyright (C) 2017-2026 Arun Sivaraman <arunsivaramanneo@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
GpuZViewer.py
-------------
Implements a TechPowerUp GPU-Z style presentation mode for GPU-Viewer.
Provides:
  - Graphics Card Tab: High-density specification sheet (Architecture, BIOS,
    IDs, Bus, Shaders, Memory, Clocks, Computing Checkboxes).
  - Sensors Tab: Real-time telemetry monitoring with sparkline graphs.
  - Summary: Machine & OS system cards following the API overview.
  - Bottom Bar: Multi-GPU switcher dropdown.
"""

import os
import re
import glob
import threading
import time
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, GdkPixbuf, Pango, Gdk, Gio

import const
import Filenames
from Common import SparklineWidget, get_gpu_stats_for_index
from SummaryViewer import (
    get_realtime_cpu_usage,
    get_realtime_cpu_temp,
    get_realtime_ram_usage,
    get_realtime_swap_usage,
    get_realtime_net_speed,
    get_realtime_cpu_core_stats,
    get_realtime_gateway_latency,
)



# ---------------------------------------------------------------------------
# GPU-Z CSS Styling
# ---------------------------------------------------------------------------

def get_gpuz_css(is_dark: bool = True) -> str:
    """Return GPU-Z CSS tailored to match the application dashboard theme."""
    if is_dark:
        return """
.gpuz-container {
    background-color: #222222;
    color: #ffffff;
    padding: 6px;
}

.gpuz-container > stack,
.gpuz-container scrolledwindow,
.gpuz-container viewport,
.gpuz-card-page {
    background-color: #181818;
}

.gpuz-container headerbar {
    background-image: none;
    background-color: #181818;
    color: #ffffff;
}

.gpuz-system-overview .summary-card {
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
    background-color: #262626;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.45);
}

.gpuz-system-overview .summary-card-header {
    background-image: linear-gradient(to bottom, #181818, #111111);
    background-color: #181818;
    border-top-left-radius: 11px;
    border-top-right-radius: 11px;
    padding: 10px 12px;
}

.gpuz-system-overview .summary-card-title {
    color: #ffffff;
    font-weight: 700;
    font-size: 13.5pt;
}

.gpuz-system-overview .summary-card-sep {
    background-color: #333333;
    min-height: 1px;
}

.gpuz-system-overview .summary-card-body {
    background-color: #262626;
    border-bottom-left-radius: 11px;
    border-bottom-right-radius: 11px;
    padding: 8px 10px 10px;
}

.gpuz-system-overview .gpuz-system-row-title {
    color: rgba(255, 255, 255, 0.82);
    font-size: 10.5pt;
    font-weight: 600;
}

.gpuz-system-overview .gpuz-system-row-value {
    color: rgba(255, 255, 255, 0.75);
    font-size: 10.5pt;
}

.gpuz-header-frame {
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 8px;
    background-image: none;
    background-color: #181818;
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.45);
    padding: 6px 10px;
    margin-bottom: 4px;
}

.gpuz-header-title {
    font-size: 13pt;
    font-weight: 700;
    letter-spacing: 0.1px;
}

.gpuz-section-box {
    margin-top: 3px;
    margin-bottom: 3px;
    padding: 0 0 5px 0;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 8px;
    background-color: #181818;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.45);
}

.gpuz-section-header {
    background-image: none;
    background-color: #181818;
    border-bottom: 1px solid #d43c50;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 6px 10px;
    margin: 0;
}


.gpuz-section-title {
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-transform: uppercase;
}

.gpuz-sensor-group-heading {
    color: #ffffff;
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-transform: uppercase;
}

.gpuz-section-heading-rule {
    background-color: rgba(255, 255, 255, 0.16);
    min-height: 1px;
}

.gpuz-section-sep {
    background-color: rgba(255, 255, 255, 0.08);
    opacity: 0.8;
    margin: 0 0 3px 0;
    min-height: 1px;
}

.gpuz-section-header .gpuz-nav-btn {
    background-color: rgba(212, 60, 80, 0.12);
    border: 1px solid #d43c50;
    color: #ff6b7d;
    border-radius: 6px;
    font-weight: 600;
    padding: 3px 10px;
}

.gpuz-section-header .gpuz-nav-btn:hover {
    background-color: #d43c50;
    color: #ffffff;
}

.gpuz-section-box > flowbox,
.gpuz-section-box > box:not(.gpuz-section-header) {
    margin-left: 6px;
    margin-right: 6px;
}

/* Classic GTK Frame for each field */
.gpuz-field-frame {
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 5px;
    background-color: #181818;
    margin: 1px 0;
    transition: 150ms ease-in-out;
}

.gpuz-field-frame:hover {
    border-color: #d43c50;
    background-color: #222222;
}

.gpuz-frame-label {
    font-size: 8pt;
    font-weight: 700;
    color: rgba(226, 232, 240, 0.78);
    letter-spacing: 0.2px;
    padding: 0 4px;
    margin-left: 4px;
}

.gpuz-frame-content {
    padding: 2px 8px 4px 8px;
    min-height: 22px;
}

.gpuz-frame-value {
    font-size: 9.5pt;
    font-weight: 600;
    color: #f8fafc;
    letter-spacing: 0.1px;
}

.gpuz-field-box {
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 4px;
    padding: 2px 6px;
    min-height: 20px;
    background-color: #181818;
}

.gpuz-api-checkbox {
    border: 0;
    border-radius: 4px;
    padding: 2px 5px;
    font-size: 8.5pt;
    font-weight: 600;
    background-color: transparent;
    opacity: 1;
    min-height: 22px;
}

.gpuz-api-supported {
    color: #2ec27e;
}

.gpuz-api-supported check {
    color: white;
    background-color: #2ec27e;
    border-color: #25a969;
    -gtk-icon-size: 13px;
    min-width: 14px;
    min-height: 14px;
}

.gpuz-api-unsupported {
    color: #e01b24;
}

.gpuz-api-unsupported check {
    color: #e01b24;
    background-color: #281818;
    border-color: #e01b24;
    -gtk-icon-size: 13px;
    min-width: 14px;
    min-height: 14px;
}

.gpuz-summary-health-card {
    border: 1px solid rgba(212, 60, 80, 0.38);
    border-left: 3px solid #d43c50;
    border-radius: 8px;
    background-color: #222222;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.38);
    padding: 8px 10px;
    min-height: 72px;
    transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}

.gpuz-summary-health-card:hover {
    border-color: rgba(212, 60, 80, 0.75);
    background-color: #292929;
    box-shadow: 0 4px 12px rgba(212, 60, 80, 0.24);
    transform: scale(1.025);
}

.gpuz-summary-health-heading,
.gpuz-api-overview-group-heading {
    color: #ffffff;
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-transform: uppercase;
}

.gpuz-api-overview-card {
    border: 1px solid rgba(212, 60, 80, 0.38);
    border-left: 3px solid #d43c50;
    border-radius: 8px;
    background-color: #222222;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.38);
    padding: 8px 10px;
    min-height: 64px;
    transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}

.gpuz-api-overview-card:hover {
    border-color: rgba(212, 60, 80, 0.75);
    background-color: #292929;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.48);
    transform: scale(1.025);
}

.gpuz-api-overview-card-vulkan {
    border-color: rgba(212, 60, 80, 0.50);
    border-left-color: #d43c50;
    background-color: #282022;
}

.gpuz-api-overview-card-vulkan:hover {
    border-color: rgba(212, 60, 80, 0.82);
    background-color: #332428;
    box-shadow: 0 4px 12px rgba(212, 60, 80, 0.30);
}

.gpuz-api-overview-card-opengl {
    border-color: rgba(53, 132, 228, 0.48);
    border-left-color: #3584e4;
    background-color: #1d2633;
    box-shadow: 0 2px 8px rgba(53, 132, 228, 0.24);
}

.gpuz-api-overview-card-opengl:hover {
    border-color: rgba(98, 160, 234, 0.80);
    background-color: #243246;
    box-shadow: 0 4px 12px rgba(53, 132, 228, 0.34);
}

.gpuz-api-overview-card-opencl {
    border-color: rgba(245, 194, 17, 0.50);
    border-left-color: #f5c211;
    background-color: #2b2818;
    box-shadow: 0 2px 8px rgba(245, 194, 17, 0.20);
}

.gpuz-api-overview-card-opencl:hover {
    border-color: rgba(245, 194, 17, 0.82);
    background-color: #353019;
    box-shadow: 0 4px 12px rgba(245, 194, 17, 0.30);
}

.gpuz-api-overview-card-vulkan_video,
.gpuz-api-overview-card-vaapi {
    border-color: rgba(45, 212, 191, 0.50);
    border-left-color: #2dd4bf;
    background-color: #1b2b2b;
}

.gpuz-api-overview-card-vulkan_video:hover,
.gpuz-api-overview-card-vaapi:hover {
    border-color: rgba(45, 212, 191, 0.82);
    background-color: #203535;
    box-shadow: 0 4px 12px rgba(45, 212, 191, 0.28);
}

.gpuz-api-overview-value {
    color: #ffffff;
    font-size: 10pt;
    font-weight: 700;
}

.gpuz-api-overview-detail {
    color: rgba(255, 255, 255, 0.62);
    font-size: 7.5pt;
}

.gpuz-summary-health-title {
    color: rgba(255, 255, 255, 0.82);
    font-size: 8pt;
    font-weight: 700;
}

.gpuz-summary-health-value {
    color: #ffffff;
    font-size: 15pt;
    font-weight: 700;
}

.gpuz-summary-health-detail {
    color: rgba(255, 255, 255, 0.72);
    font-size: 8pt;
}

.gpuz-sensor-metric-card {
    border: 1px solid rgba(212, 60, 80, 0.38);
    border-left: 3px solid #d43c50;
    border-radius: 8px;
    background-color: #222222;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.38);
    padding: 8px 10px;
    min-height: 72px;
    transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}

.gpuz-sensor-metric-card:hover {
    border-color: rgba(212, 60, 80, 0.75);
    background-color: #292929;
    box-shadow: 0 4px 12px rgba(212, 60, 80, 0.24);
    transform: scale(1.025);
}

.gpuz-sensor-metric-card .gpuz-summary-health-value {
    font-size: 16pt;
}

.gpuz-card-page .gpuz-header-title {
    font-size: 14pt;
}

.gpuz-card-page .gpuz-section-title {
    font-size: 9pt;
}

.gpuz-card-page .gpuz-frame-label {
    font-size: 8.5pt;
}

.gpuz-card-page .gpuz-frame-value {
    font-size: 10.5pt;
}

.gpuz-card-page .gpuz-frame-content {
    min-height: 24px;
    padding: 3px 7px 4px;
}

.gpuz-card-page .gpuz-api-checkbox {
    font-size: 9.5pt;
    min-height: 25px;
}
"""
    else:
        return """
.gpuz-container {
    background-color: #dcdcdc;
    color: rgba(0, 0, 0, 0.87);
    padding: 6px;
}

.gpuz-container > stack,
.gpuz-container scrolledwindow,
.gpuz-container viewport,
.gpuz-card-page {
    background-color: #F8F8F8;
}

.gpuz-container headerbar {
    background-image: none;
    background-color: #2B2B2B;
    color: #F8F8F8;
}

.gpuz-system-overview .summary-card {
    border: 1px solid rgba(15, 23, 42, 0.12);
    border-radius: 12px;
    background-color: #f8fafc;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.06), 0 1px 3px rgba(15, 23, 42, 0.04);
}

.gpuz-system-overview .summary-card-header {
    background-image: linear-gradient(to bottom, #1e2430, #161b24);
    background-color: #1e2430;
    border-top-left-radius: 11px;
    border-top-right-radius: 11px;
    padding: 10px 12px;
}

.gpuz-system-overview .summary-card-title {
    color: #f8fafc;
    font-weight: 700;
    font-size: 13.5pt;
}

.gpuz-system-overview .summary-card-sep {
    background-color: rgba(0, 0, 0, 0.08);
    min-height: 1px;
}

.gpuz-system-overview .summary-card-body {
    background-color: #f8fafc;
    border-bottom-left-radius: 11px;
    border-bottom-right-radius: 11px;
    padding: 8px 10px 10px;
}

.gpuz-system-overview .gpuz-system-row-title {
    color: #334155;
    font-size: 10.5pt;
    font-weight: 600;
}

.gpuz-system-overview .gpuz-system-row-value {
    color: #0f172a;
    font-size: 10.5pt;
}

.gpuz-header-frame {
    border: 1px solid rgba(15, 23, 42, 0.12);
    border-radius: 8px;
    background-image: none;
    background-color: #F8F8F8;
    padding: 8px 12px;
    margin-bottom: 4px;
}

.gpuz-header-title {
    font-size: 13pt;
    font-weight: 700;
    color: rgba(0, 0, 0, 0.87);
    letter-spacing: 0.1px;
}

.gpuz-header-frame .dim-label {
    color: rgba(0, 0, 0, 0.65);
}

.gpuz-section-box {
    margin-top: 3px;
    margin-bottom: 3px;
    padding: 0 0 5px 0;
    border: 1px solid rgba(15, 23, 42, 0.12);
    border-radius: 8px;
    background-color: #F8F8F8;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.06);
}

.gpuz-section-header {
    background-image: none;
    background-color: #2B2B2B;
    border-bottom: 1px solid #d43c50;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 6px 10px;
    margin: 0;
}

.gpuz-summary-health-card {
    border: 1px solid rgba(212, 60, 80, 0.32);
    border-left: 3px solid #d43c50;
    border-radius: 8px;
    background-color: #ffffff;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
    padding: 8px 10px;
    min-height: 72px;
    transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}

.gpuz-summary-health-card:hover {
    border-color: rgba(212, 60, 80, 0.65);
    background-color: #fffafa;
    box-shadow: 0 4px 12px rgba(212, 60, 80, 0.18);
    transform: scale(1.025);
}

.gpuz-summary-health-heading,
.gpuz-api-overview-group-heading {
    color: rgba(0, 0, 0, 0.87);
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-transform: uppercase;
}

.gpuz-api-overview-card {
    border: 1px solid rgba(212, 60, 80, 0.32);
    border-left: 3px solid #d43c50;
    border-radius: 8px;
    background-color: #ffffff;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
    padding: 8px 10px;
    min-height: 64px;
    transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}

.gpuz-api-overview-card:hover {
    border-color: rgba(212, 60, 80, 0.65);
    background-color: #fffafa;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.18);
    transform: scale(1.025);
}

.gpuz-api-overview-card-vulkan {
    border-color: rgba(212, 60, 80, 0.42);
    border-left-color: #d43c50;
    background-color: #fffafa;
}

.gpuz-api-overview-card-vulkan:hover {
    border-color: rgba(212, 60, 80, 0.72);
    background-color: #fff0f2;
    box-shadow: 0 4px 12px rgba(212, 60, 80, 0.22);
}

.gpuz-api-overview-card-opengl {
    border-color: rgba(28, 113, 216, 0.36);
    border-left-color: #1c71d8;
    background-color: #f3f8ff;
    box-shadow: 0 2px 8px rgba(28, 113, 216, 0.15);
}

.gpuz-api-overview-card-opengl:hover {
    border-color: rgba(28, 113, 216, 0.65);
    background-color: #eaf3ff;
    box-shadow: 0 4px 12px rgba(28, 113, 216, 0.24);
}

.gpuz-api-overview-card-opencl {
    border-color: rgba(181, 137, 0, 0.40);
    border-left-color: #b58900;
    background-color: #fff9e6;
    box-shadow: 0 2px 8px rgba(181, 137, 0, 0.16);
}

.gpuz-api-overview-card-opencl:hover {
    border-color: rgba(181, 137, 0, 0.70);
    background-color: #fff3cc;
    box-shadow: 0 4px 12px rgba(181, 137, 0, 0.24);
}

.gpuz-api-overview-card-vulkan_video,
.gpuz-api-overview-card-vaapi {
    border-color: rgba(13, 148, 136, 0.38);
    border-left-color: #0d9488;
    background-color: #f0fdfa;
}

.gpuz-api-overview-card-vulkan_video:hover,
.gpuz-api-overview-card-vaapi:hover {
    border-color: rgba(13, 148, 136, 0.68);
    background-color: #e6fffb;
    box-shadow: 0 4px 12px rgba(13, 148, 136, 0.18);
}

.gpuz-api-overview-value {
    color: rgba(0, 0, 0, 0.87);
    font-size: 10pt;
    font-weight: 700;
}

.gpuz-api-overview-detail {
    color: rgba(0, 0, 0, 0.62);
    font-size: 7.5pt;
}

.gpuz-summary-health-title {
    color: rgba(0, 0, 0, 0.65);
    font-size: 8pt;
    font-weight: 700;
}

.gpuz-summary-health-value {
    color: rgba(0, 0, 0, 0.87);
    font-size: 15pt;
    font-weight: 700;
}

.gpuz-summary-health-detail {
    color: rgba(0, 0, 0, 0.65);
    font-size: 8pt;
}

.gpuz-sensor-metric-card {
    border: 1px solid rgba(212, 60, 80, 0.32);
    border-left: 3px solid #d43c50;
    border-radius: 8px;
    background-color: #ffffff;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.12);
    padding: 8px 10px;
    min-height: 72px;
    transition: background-color 140ms ease, border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
}

.gpuz-sensor-metric-card:hover {
    border-color: rgba(212, 60, 80, 0.65);
    background-color: #fffafa;
    box-shadow: 0 4px 12px rgba(212, 60, 80, 0.18);
    transform: scale(1.025);
}

.gpuz-sensor-metric-card .gpuz-summary-health-value {
    font-size: 16pt;
}

.gpuz-section-header image {
    color: #F8F8F8;
}

.gpuz-section-title {
    font-size: 8.5pt;
    font-weight: 800;
    color: #F8F8F8;
    letter-spacing: 0.6px;
    text-transform: uppercase;
}

.gpuz-sensor-group-heading {
    color: #0f172a;
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 0.6px;
    text-transform: uppercase;
}

.gpuz-section-heading-rule {
    background-color: rgba(15, 23, 42, 0.18);
    min-height: 1px;
}

.gpuz-section-sep {
    background-color: rgba(0, 0, 0, 0.08);
    opacity: 0.5;
    margin: 0 0 3px 0;
    min-height: 1px;
}

.gpuz-section-header .gpuz-nav-btn {
    background-color: rgba(212, 60, 80, 0.12);
    border: 1px solid #d43c50;
    color: #d43c50;
    border-radius: 6px;
    font-weight: 600;
    padding: 3px 10px;
}

.gpuz-section-header .gpuz-nav-btn:hover {
    background-color: #d43c50;
    border-color: #d43c50;
    color: #ffffff;
}

.gpuz-section-box > flowbox,
.gpuz-section-box > box:not(.gpuz-section-header) {
    margin-left: 6px;
    margin-right: 6px;
}

/* Classic GTK Frame for each field */
.gpuz-field-frame {
    border: 1px solid rgba(15, 23, 42, 0.10);
    border-radius: 5px;
    background-color: #F8F8F8;
    margin: 1px 0;
    transition: 150ms ease-in-out;
}

.gpuz-field-frame:hover {
    border-color: #d43c50;
    background-color: #F8F8F8;
}

.gpuz-frame-label {
    font-size: 8pt;
    font-weight: 700;
    color: rgba(15, 23, 42, 0.72);
    letter-spacing: 0.2px;
    padding: 0 4px;
    margin-left: 4px;
}

.gpuz-frame-content {
    padding: 2px 8px 4px 8px;
    min-height: 22px;
}

.gpuz-frame-value {
    font-size: 9.5pt;
    font-weight: 600;
    color: #0f172a;
    letter-spacing: 0.1px;
}

.gpuz-field-box {
    border: 1px solid rgba(15, 23, 42, 0.10);
    border-radius: 4px;
    padding: 2px 6px;
    min-height: 20px;
    background-color: #F8F8F8;
}

.gpuz-api-checkbox {
    border: 0;
    border-radius: 4px;
    padding: 2px 5px;
    font-size: 8.5pt;
    font-weight: 600;
    background-color: transparent;
    opacity: 1;
    min-height: 22px;
}

.gpuz-api-supported {
    color: #16a34a;
}

.gpuz-api-supported check {
    color: white;
    background-color: #16a34a;
    border-color: #15803d;
    -gtk-icon-size: 13px;
    min-width: 14px;
    min-height: 14px;
}

.gpuz-api-unsupported {
    color: #dc2626;
}

.gpuz-api-unsupported check {
    color: #dc2626;
    background-color: #ffffff;
    border-color: #dc2626;
    -gtk-icon-size: 13px;
    min-width: 14px;
    min-height: 14px;
}

.gpuz-card-page .gpuz-header-title {
    font-size: 14pt;
}

.gpuz-card-page .gpuz-section-title {
    font-size: 9pt;
}

.gpuz-card-page .gpuz-frame-label {
    font-size: 8.5pt;
}

.gpuz-card-page .gpuz-frame-value {
    font-size: 10.5pt;
}

.gpuz-card-page .gpuz-frame-content {
    min-height: 24px;
    padding: 3px 7px 4px;
}

.gpuz-card-page .gpuz-api-checkbox {
    font-size: 9.5pt;
    min-height: 25px;
}
"""


GPUZ_CSS = get_gpuz_css(True)


def _clean_device_type(raw_type: str) -> str:
    """Format Vulkan/OpenCL device types like PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU into Integrated GPU."""
    if not raw_type:
        return "—"
    t = str(raw_type).strip()
    for prefix in ("VK_PHYSICAL_DEVICE_TYPE_", "PHYSICAL_DEVICE_TYPE_"):
        if t.startswith(prefix):
            t = t[len(prefix):]
            break
    t = t.replace("_", " ").title()
    t = re.sub(r'\bGpu\b', 'GPU', t)
    t = re.sub(r'\bCpu\b', 'CPU', t)
    return t.strip() or "—"


def _clean_version(ver_str: str) -> str:
    """Strip redundant packed integers like (4211051) and trailing whitespace."""
    if not ver_str:
        return "—"
    s = str(ver_str).strip()
    s = re.sub(r'\s*\(\d+\)$', '', s).strip()
    return s if s else "—"


def _get_enabled_display_gpu_indices(drm_root: str = "/sys/class/drm") -> set[int]:
    """Return DRM card indices with an enabled display connector."""
    active_indices = set()
    connector_paths = glob.glob(os.path.join(drm_root, "card[0-9]*-*", "enabled"))
    for connector_path in connector_paths:
        connector_name = os.path.basename(os.path.dirname(connector_path))
        match = re.match(r"card(\d+)-", connector_name)
        if not match:
            continue
        try:
            with open(connector_path, "r", encoding="utf-8") as connector_file:
                if connector_file.read().strip().lower() == "enabled":
                    active_indices.add(int(match.group(1)))
        except OSError:
            continue
    return active_indices


def _prioritize_display_gpus(gpus: list, active_indices: set[int]) -> list:
    """Move GPUs driving an enabled display ahead of other detected GPUs."""
    if not active_indices:
        return list(gpus)

    active = []
    idle = []
    for gpu in gpus:
        is_drm_gpu = re.fullmatch(r"card\d+", gpu.get("card_name", "")) is not None
        if is_drm_gpu and gpu.get("card_index") in active_indices:
            active.append(gpu)
        else:
            idle.append(gpu)
    return active + idle if active else list(gpus)


def _find_gpu_index(gpus: list, target: dict) -> int | None:
    """Find a GPU's current list position by its stable DRM identity."""
    if not target:
        return None
    target_name = target.get("card_name")
    if target_name:
        for index, gpu in enumerate(gpus):
            if gpu.get("card_name") == target_name:
                return index
    target_card_index = target.get("card_index")
    if target_card_index is not None:
        for index, gpu in enumerate(gpus):
            if gpu.get("card_index") == target_card_index:
                return index
    return None


class GpuZView(Gtk.Box):
    """
    Main GPU-Z Style container widget.
    Integrates Graphics Card and Sensors tabs with a GPU switcher bottom bar.
    """

    def __init__(
        self,
        app,
        results: dict,
        summary_data: dict = None,
        embedded: bool = False,
        sensor_only: bool = False,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.app = app
        self.results = results or {}
        self.summary_data = summary_data or {}
        self.embedded = embedded
        self.sensor_only = sensor_only
        self.selected_gpu_idx = 0
        self._last_display_gpu_check = 0.0
        self._updating_gpu_order = False
        self.sensor_timer_id = 0
        self._css_provider = None
        self.header_bar = None
        self.dashboard_button = None
        self.theme_btn = None
        self.repository_btn = None
        self._summary_metric_cards = {}
        self.add_css_class("gpuz-container")

        self.set_vexpand(True)
        self.set_hexpand(True)

        # Build view stack and tab switcher
        self.view_stack = Adw.ViewStack()
        self.view_stack.set_vexpand(True)

        self.tab_switcher = Adw.ViewSwitcher()
        self.tab_switcher.set_stack(self.view_stack)
        self.tab_switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)

        if not embedded and not sensor_only:
            # Header bar for standalone GPU-Z View
            self.header_bar = Adw.HeaderBar()
            self.header_bar.set_title_widget(self.tab_switcher)

            # Back / Dashboard Mode button on top left
            self.dashboard_button = Gtk.Button()
            self.dashboard_button.set_icon_name("view-grid-symbolic")
            self.dashboard_button.add_css_class("flat")
            self.dashboard_button.set_tooltip_text("Switch to Dashboard View")
            self.dashboard_button.connect("clicked", lambda _: self.app.set_view_mode("dashboard"))
            self.header_bar.pack_start(self.dashboard_button)

            # Theme and repository controls on the right
            self.repository_btn = Gtk.Button()
            self.repository_btn.add_css_class("flat")
            self.repository_btn.set_tooltip_text("Open GPU-Viewer GitHub repository")
            self.repository_btn.connect("clicked", self._open_repository)
            self.header_bar.pack_end(self.repository_btn)

            if hasattr(self.app, "_on_theme_button_clicked"):
                self.theme_btn = Gtk.Button()
                self.theme_btn.add_css_class("flat")
                self.theme_btn.connect("clicked", self._on_theme_btn_clicked)
                self.header_bar.pack_end(self.theme_btn)

            self.append(self.header_bar)

        # Apply initial theme matching dashboard
        self.apply_theme()

        # Extract GPUs
        self.gpus = _prioritize_display_gpus(
            self._extract_gpu_list(),
            _get_enabled_display_gpu_indices(),
        )
        if sensor_only:
            summary_view = getattr(self.app, "summary_gpuz_view", None)
            summary_gpu = (
                summary_view._get_current_gpu()
                if summary_view is not None and hasattr(summary_view, "_get_current_gpu")
                else {}
            )
            summary_idx = _find_gpu_index(self.gpus, summary_gpu)
            if summary_idx is not None:
                self.selected_gpu_idx = summary_idx
            else:
                summary_idx = getattr(summary_view, "selected_gpu_idx", 0)
                if summary_idx < len(self.gpus):
                    self.selected_gpu_idx = summary_idx

        if sensor_only:
            self.gpu_selector_bar = self._build_gpu_selector_bar()
            self.append(self.gpu_selector_bar)
            self.sensors_page = self._build_sensors_tab()
            self.append(self.sensors_page)
            self.connect("destroy", self._on_destroy)
            self._start_sensor_polling()
            return

        # Build Tab 1: Graphics Card
        self.card_page = self._build_graphics_card_tab()
        self.view_stack.add_titled_with_icon(
            self.card_page, "card", "Graphics Card", "video-display-symbolic"
        )

        if not embedded:
            # Keep the graphics and sensor tabs in standalone GPU-Z mode.
            self.sensors_page = self._build_sensors_tab()
            self.view_stack.add_titled_with_icon(
                self.sensors_page, "sensors", "Sensors", "utilities-system-monitor-symbolic"
            )

        self.gpu_selector_bar = self._build_gpu_selector_bar()
        self.append(self.gpu_selector_bar)
        if self.embedded:
            self.summary_health_strip = self._build_summary_health_strip()
            self.append(self.summary_health_strip)
            self.api_overview = self._build_api_overview()
            self.append(self.api_overview)
        else:
            self.append(self.view_stack)

        # Connect cleanup on destroy
        self.connect("destroy", self._on_destroy)

        # Start sensor polling
        self._start_sensor_polling()

    def _on_theme_btn_clicked(self, button):
        if hasattr(self.app, "_on_theme_button_clicked"):
            self.app._on_theme_button_clicked(button)

    def apply_theme(self, is_dark: bool = None):
        """Synchronize GPU-Z styling and theme toggle with the application theme preference."""
        if is_dark is None:
            is_dark = self.app.config.get_theme_preference() if (self.app and hasattr(self.app, 'config')) else True
        self.is_dark = is_dark
        if hasattr(self, 'theme_btn') and self.theme_btn:
            self.theme_btn.set_icon_name("display-brightness-symbolic" if is_dark else "weather-clear-night-symbolic")
            self.theme_btn.set_tooltip_text("Switch to Light Theme" if is_dark else "Switch to Dark Theme")
            self.theme_btn.set_sensitive(True)
        if self.repository_btn is not None:
            logo_path = self._resolve_image_path("github.png")
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(logo_path, 16, 16, True)
            logo = Gtk.Picture.new_for_pixbuf(pixbuf)
            logo.set_size_request(16, 16)
            self.repository_btn.set_child(logo)

        css_data = get_gpuz_css(is_dark)
        display = Gdk.Display.get_default()
        if hasattr(self, '_css_provider') and self._css_provider and display:
            try:
                Gtk.StyleContext.remove_provider_for_display(display, self._css_provider)
            except Exception:
                pass
        self._css_provider = Gtk.CssProvider()
        self._css_provider.load_from_data(css_data.encode("utf-8"))
        if display:
            Gtk.StyleContext.add_provider_for_display(
                display,
                self._css_provider,
                Gtk.STYLE_PROVIDER_PRIORITY_USER,
            )
        if hasattr(self, "gpu_selector_logo"):
            self._update_gpu_selector_logo()

    def _open_repository(self, _button):
        if not Gio.AppInfo.launch_default_for_uri(const.GITHUB_LINK, None):
            print(f"Could not open GPU-Viewer repository: {const.GITHUB_LINK}")

    # -----------------------------------------------------------------------
    # Multi-GPU List & Data Helpers
    # -----------------------------------------------------------------------

    def _extract_gpu_list(self) -> list:
        """Extract available GPU list from summary_data or /sys/class/drm."""
        raw_gpus = self.summary_data.get("gpui_stats", [])
        valid_gpus = [
            g for g in raw_gpus
            if (g.get("vendor_id") or g.get("device_id"))
            and re.fullmatch(r'card\d+', g.get("card_name", ""))
        ]
        if valid_gpus:
            return valid_gpus

        # Fallback probe if summary_data was not yet gathered
        gpus = []
        card_dirs = sorted(glob.glob("/sys/class/drm/card[0-9]*"))
        for card_dir in card_dirs:
            card_name = os.path.basename(card_dir)
            if not re.fullmatch(r'card\d+', card_name):
                continue
            device_path = f"{card_dir}/device"
            if not os.path.isdir(device_path):
                continue

            vendor_id = ""
            device_id = ""
            if os.path.exists(f"{device_path}/vendor"):
                try:
                    with open(f"{device_path}/vendor", "r") as f:
                        vendor_id = f.read().strip()
                except Exception:
                    pass
            if os.path.exists(f"{device_path}/device"):
                try:
                    with open(f"{device_path}/device", "r") as f:
                        device_id = f.read().strip()
                except Exception:
                    pass

            if not vendor_id and not device_id:
                continue

            m = re.search(r'\d+', card_name)
            idx = int(m.group(0)) if m else 0
            gpus.append({
                "card_index": idx,
                "card_name": card_name,
                "vendor_id": vendor_id,
                "device_id": device_id,
                "stats": get_gpu_stats_for_index(idx) or {},
            })

        if gpus:
            return gpus

        # Fallback to Vulkan physical devices (filtering out CPU software renderers like llvmpipe)
        vk_devices = self.summary_data.get("vulkan", {}).get("devices", [])
        phys_devs = [
            d for d in vk_devices
            if "CPU" not in d.get("device_type", "").upper() and "LLVMPIPE" not in d.get("name", "").upper()
        ]
        if not phys_devs and vk_devices:
            phys_devs = vk_devices

        for i, dev in enumerate(phys_devs):
            gpus.append({
                "card_index": i,
                "card_name": f"vulkan{i}",
                "vendor_id": dev.get("vendor_id", ""),
                "device_id": dev.get("device_id", ""),
                "stats": {},
            })

        return gpus

    def _get_current_gpu(self) -> dict:
        """Return the dictionary for the currently selected GPU."""
        if 0 <= self.selected_gpu_idx < len(self.gpus):
            return self.gpus[self.selected_gpu_idx]
        return self.gpus[0] if self.gpus else {}

    def _get_vulkan_device(self, vendor_id, device_id) -> dict | None:
        """Find matching Vulkan device entry. Returns None if no device matches."""
        vk_devices = self.summary_data.get("vulkan", {}).get("devices", [])
        if not vk_devices:
            return None
        if not vendor_id and not device_id:
            idx = getattr(self, "selected_gpu_idx", 0)
            if 0 <= idx < len(vk_devices):
                return vk_devices[idx]
            return vk_devices[0]
        try:
            v_int = int(vendor_id, 16) if vendor_id else None
            d_int = int(device_id, 16) if device_id else None
        except ValueError:
            v_int = None
            d_int = None

        for dev in vk_devices:
            vk_v = dev.get("vendor_id")
            vk_d = dev.get("device_id")
            if vk_v and vk_d:
                try:
                    if int(vk_v, 16) == v_int and int(vk_d, 16) == d_int:
                        return dev
                except ValueError:
                    pass
        return None

    def _get_all_opencl_devices_for_gpu(self, gpu: dict) -> list[tuple[dict, dict]]:
        """
        Find and return ALL matching (platform, device) tuples for the specified GPU dict.
        Matches based on PCIe topology, Vendor ID, Device ID, device name, and device type.
        Returns a list of (platform, device) tuples sorted by match score descending.
        """
        cl_data = self.summary_data.get("opencl", {})
        platforms = cl_data.get("platforms", [])
        if not platforms or not gpu:
            return []

        candidates = []
        for plat in platforms:
            for dev in plat.get("devices", []):
                candidates.append((plat, dev))

        if not candidates:
            return []

        v_id = gpu.get("vendor_id", "")
        d_id = gpu.get("device_id", "")

        def parse_hex_id(value):
            try:
                return int(value, 16) if value else None
            except ValueError:
                return None

        def normalize_pci_address(value):
            match = re.search(
                r'(?:(?P<domain>[0-9a-f]{4}):)?(?P<bus>[0-9a-f]{2}):'
                r'(?P<device>[0-9a-f]{2})\.(?P<function>[0-7])',
                str(value or ""),
                re.IGNORECASE,
            )
            if not match:
                return None
            return (
                match.group("domain").lower() if match.group("domain") else None,
                f'{match.group("bus").lower()}:{match.group("device").lower()}.{match.group("function")}',
            )

        def pci_addresses_match(first, second):
            return bool(
                first
                and second
                and first[1] == second[1]
                and (first[0] is None or second[0] is None or first[0] == second[0])
            )

        gpu_pci = normalize_pci_address(gpu.get("pci_address"))
        gpu_name = self._get_gpu_display_name(gpu).lower()

        gpu_v_int = parse_hex_id(v_id)
        gpu_d_int = parse_hex_id(d_id)

        # Filter candidates of the same vendor to rank relative index
        same_vendor_candidates_by_platform = {}
        for plat, dev in candidates:
            dev_v = dev.get("vendor_id", "")
            dev_v_int = parse_hex_id(dev_v)
            dev_d_int = parse_hex_id(dev.get("device_id", ""))
            dev_type = (dev.get("device_type") or "").upper()
            if not ("GPU" in dev_type or "ACCELERATOR" in dev_type):
                continue
            if gpu_v_int is not None and dev_v_int is not None and gpu_v_int != dev_v_int:
                continue
            if gpu_d_int is not None and dev_d_int is not None and gpu_d_int != dev_d_int:
                continue

            same_vendor = bool(gpu_v_int is not None and dev_v_int is not None and gpu_v_int == dev_v_int)
            if not same_vendor and gpu_v_int == 0x1002:
                d_vend = (dev.get("vendor") or "").lower()
                p_name = (plat.get("name") or "").lower()
                same_vendor = any(w in d_vend or w in p_name for w in ("amd", "advanced micro", "radeon", "rusticl"))
            elif not same_vendor and gpu_v_int == 0x10de:
                d_vend = (dev.get("vendor") or "").lower()
                p_name = (plat.get("name") or "").lower()
                same_vendor = any(w in d_vend or w in p_name for w in ("nvidia", "cuda"))
            elif not same_vendor and gpu_v_int == 0x8086:
                d_vend = (dev.get("vendor") or "").lower()
                p_name = (plat.get("name") or "").lower()
                same_vendor = "intel" in d_vend or "intel" in p_name

            if same_vendor:
                same_vendor_candidates_by_platform.setdefault(id(plat), []).append((plat, dev))

        # Use device ID too, so identical-model GPUs can be mapped independently.
        same_vendor_gpus = [gpu]
        if gpu_v_int is not None:
            same_vendor_gpus = []
            for g in self.gpus:
                peer_v_int = parse_hex_id(g.get("vendor_id", ""))
                peer_d_int = parse_hex_id(g.get("device_id", ""))
                if peer_v_int != gpu_v_int:
                    continue
                if gpu_d_int is not None and peer_d_int is not None and peer_d_int != gpu_d_int:
                    continue
                same_vendor_gpus.append(g)
        relative_gpu_idx = next(
            (i for i, peer in enumerate(same_vendor_gpus) if peer is gpu),
            0,
        )

        scored_candidates = []

        for plat, dev in candidates:
            dev_v_int = parse_hex_id(dev.get("vendor_id", ""))
            dev_d_int = parse_hex_id(dev.get("device_id", ""))
            if gpu_v_int is not None and dev_v_int is not None and gpu_v_int != dev_v_int:
                continue
            if gpu_d_int is not None and dev_d_int is not None and gpu_d_int != dev_d_int:
                continue

            dev_pci = normalize_pci_address(dev.get("pci_address"))
            pci_match = pci_addresses_match(gpu_pci, dev_pci)
            if gpu_pci and dev_pci and not pci_match:
                continue

            platform_candidates = same_vendor_candidates_by_platform.get(id(plat), [])
            candidate_index = next(
                (i for i, candidate in enumerate(platform_candidates) if candidate[1] is dev),
                None,
            )
            if len(same_vendor_gpus) > 1 and not pci_match:
                if len(platform_candidates) != len(same_vendor_gpus):
                    continue
                if candidate_index != relative_gpu_idx:
                    continue

            score = 0
            dev_type = (dev.get("device_type") or "").upper()
            is_gpu = "GPU" in dev_type or "ACCELERATOR" in dev_type
            if is_gpu:
                score += 50
            else:
                score -= 30

            # 1. PCIe topology / bus address
            if pci_match:
                score += 300

            # 2. Vendor ID / Name
            dev_v = dev.get("vendor_id", "")

            if gpu_v_int is not None and dev_v_int is not None:
                if gpu_v_int == dev_v_int:
                    score += 120
            else:
                d_vend = (dev.get("vendor") or "").lower()
                p_name = (plat.get("name") or "").lower()
                d_name = (dev.get("name") or "").lower()
                if gpu_v_int == 0x1002:
                    if any(w in d_vend or w in p_name or w in d_name for w in ["amd", "advanced micro", "radeon", "rusticl"]):
                        score += 60
                    elif any(w in d_vend or w in p_name for w in ["nvidia", "intel"]):
                        score -= 200
                elif gpu_v_int == 0x10de:
                    if any(w in d_vend or w in p_name or w in d_name for w in ["nvidia", "cuda", "geforce", "quadro"]):
                        score += 60
                    elif any(w in d_vend or w in p_name for w in ["amd", "intel"]):
                        score -= 200
                elif gpu_v_int == 0x8086:
                    if any(w in d_vend or w in p_name or w in d_name for w in ["intel", "arc", "iris", "xe"]):
                        score += 60
                    elif any(w in d_vend or w in p_name for w in ["amd", "nvidia"]):
                        score -= 200

            # 3. Device ID
            if gpu_d_int is not None and dev_d_int is not None:
                if gpu_d_int == dev_d_int:
                    score += 150

            # 4. Name substrings
            d_name = (dev.get("name") or "").lower()
            board = (dev.get("board_name") or "").lower()
            for token in re.findall(r'[A-Za-z0-9]+', gpu_name):
                if len(token) >= 3 and token not in ("gpu", "card", "graphics", "device"):
                    if token in d_name or token in board:
                        score += 25

            # 5. Relative index match among same vendor
            if candidate_index == relative_gpu_idx:
                score += 40

            if score > 0:
                scored_candidates.append((score, (plat, dev)))

        if scored_candidates:
            scored_candidates.sort(key=lambda x: x[0], reverse=True)
            return [cand for _, cand in scored_candidates]

        if len(self.gpus) == 1 and len(candidates) == 1:
            dev_type = (candidates[0][1].get("device_type") or "").upper()
            if "GPU" in dev_type or "ACCELERATOR" in dev_type:
                return [candidates[0]]

        return []

    def _get_opencl_device_for_gpu(self, gpu: dict) -> tuple[dict | None, dict | None]:
        """Find and return the best matching (platform, device) tuple for the GPU."""
        all_devs = self._get_all_opencl_devices_for_gpu(gpu)
        if all_devs:
            return all_devs[0]
        return None, None

        return None, None

    def _get_gpu_display_name(self, gpu: dict) -> str:
        """Resolve clean display name for the GPU."""
        v_id = gpu.get("vendor_id", "")
        d_id = gpu.get("device_id", "")
        vk_dev = self._get_vulkan_device(v_id, d_id)
        if vk_dev:
            if vk_dev.get("deviceName"):
                return vk_dev["deviceName"]
            if vk_dev.get("name"):
                return vk_dev["name"]
        
        # Vendor fallback
        try:
            v_int = int(v_id, 16)
            if v_int == 0x10de:
                return f"NVIDIA GeForce (Device {d_id})"
            elif v_int == 0x1002:
                return f"AMD Radeon (Device {d_id})"
            elif v_int == 0x8086:
                return f"Intel Graphics (Device {d_id})"
        except Exception:
            pass
        return f"Graphics Card ({gpu.get('card_name', 'GPU')})"

    def _resolve_image_path(self, filename: str) -> str:
        """Resolve an image filename safely across development and installed environments."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(base_dir, "Images", filename)
        if os.path.exists(candidate):
            return candidate
        for prefix in ("../Images", "Images"):
            p = os.path.join(prefix, filename)
            if os.path.exists(p):
                return p
        return os.path.join(base_dir, "Images", filename)

    def _load_header_logo_pixbuf(self, path: str, size: int = 38) -> GdkPixbuf.Pixbuf:
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)

    def _get_distro_logo_path(self, os_str: str) -> str:
        """Return the official Linux distribution logo image path based on OS name."""
        query = (os_str or "").lower()
        if not query or query == "—":
            if os.path.exists("/etc/os-release"):
                try:
                    with open("/etc/os-release", "r") as f:
                        query = f.read().lower()
                except Exception:
                    pass

        mapping = [
            ("cachy", "CachyOS_Logo.png"),
            ("nobara", "nobara.png"),
            ("endeavour", "endeavouros-icon.png"),
            ("reborn", "RebornOS_Icon.png"),
            ("rhino", "Rhino_Linux.png"),
            ("solus", "Solus.svg"),
            ("nixos", "NixOS.png"),
            ("steam", "Steam_icon_logo.png"),
            ("anduin", "anduinos_logo.svg"),
            ("kubuntu", "Kubuntu_logo.png"),
            ("lubuntu", "Lubuntu_logo.svg"),
            ("xubuntu", "xubuntu.png"),
            ("budgie", "Ubuntu_Budgie.png"),
            ("studio", "Ubuntu_Studio.png"),
            ("pop", "pop_os.png"),
            ("mint", "linux_mint.png"),
            ("manjaro", "Manjaro-log.png"),
            ("fedora", "Fedora_icon.png"),
            ("arch", "arch.png"),
            ("debian", "debian.png"),
            ("ubuntu", "Ubuntu.png"),
            ("suse", "open_suse.png"),
            ("opensuse", "open_suse.png"),
            ("elementary", "elementaryOS.png"),
            ("zorin", "Zorin_Logo.svg"),
            ("mx", "MX_Linux_logo.svg"),
            ("lite", "Linux-Lite-Logo.png"),
            ("mandriva", "Mandriva.png"),
        ]
        for key, img_name in mapping:
            if key in query:
                return self._resolve_image_path(img_name)

        return self._resolve_image_path("about-us.png")

    # -----------------------------------------------------------------------
    # Tab 1: Graphics Card Specification Sheet
    # -----------------------------------------------------------------------

    def _build_graphics_card_tab(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.card_scroll = scroll

        self.card_content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.card_content_box.add_css_class("gpuz-card-page")
        self.card_content_box.set_margin_start(8)
        self.card_content_box.set_margin_end(8)
        self.card_content_box.set_margin_top(6)
        self.card_content_box.set_margin_bottom(8)

        self._refresh_graphics_card_content()
        scroll.set_child(self.card_content_box)
        return scroll

    def _refresh_graphics_card_content(self):
        """Regenerate the Graphics Card metrics sheet for the selected GPU.

        Shows live API version data and GPU hardware metrics instead of a
        static database lookup — covering Vulkan, Vulkan Video, OpenGL,
        EGL, OpenCL and GPU hardware stats.
        """
        # Clear previous children
        child = self.card_content_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            if child is not getattr(self, "_api_overview_content", None):
                self.card_content_box.remove(child)
            child = nxt

        # Reset live-update label registry for this GPU
        self._hw_live_labels = {}

        gpu = self._get_current_gpu()
        v_id = gpu.get("vendor_id", "")
        d_id = gpu.get("device_id", "")
        vk_dev = self._get_vulkan_device(v_id, d_id) or {}
        stats = gpu.get("stats", {}) or get_gpu_stats_for_index(gpu.get("card_index", 0)) or {}

        # Pull parsed summary blobs (populated by background worker)
        vk_data   = self.summary_data.get("vulkan",       {})
        vk_video_data = self.summary_data.get("vulkan_video", {}) or {}
        gl_data   = self.summary_data.get("opengl",       {})
        cl_data   = self.summary_data.get("opencl",       {})

        # ── Pre-compute API Capabilities & Devices ──────────────────────
        # OpenCL matching
        matched_devices = self._get_all_opencl_devices_for_gpu(gpu)
        has_gpu_opencl = bool(matched_devices)

        # Ray tracing and Mesh shader support
        vk_exts = vk_dev.get("extensions", [])
        has_rt = vk_dev.get("has_ray_tracing")
        if has_rt is None:
            exts_lower = [e.lower() for e in vk_exts]
            has_rt = any("ray_tracing" in e or "ray_query" in e or "acceleration_structure" in e for e in exts_lower)
        has_mesh = vk_dev.get("has_mesh_shader")
        if has_mesh is None:
            exts_lower = [e.lower() for e in vk_exts]
            has_mesh = any("mesh_shader" in e for e in exts_lower)
        has_vulkan_video = bool(
            vk_dev.get("video_decode_profiles")
            or vk_dev.get("video_encode_profiles")
            or vk_video_data.get("supported")
        )

        # Fallback to inspecting vulkaninfo output directly if extensions list wasn't populated
        if not vk_exts and not has_rt and not has_mesh and os.path.exists(Filenames.vulkaninfo_output_file):
            try:
                with open(Filenames.vulkaninfo_output_file, "r") as f:
                    v_content = f.read()
                blocks = re.split(r'\nGPU\d+:', "\n" + v_content)
                target_block = None
                dev_name = vk_dev.get("name") or vk_dev.get("deviceName", "")
                dev_id = vk_dev.get("device_id") or d_id
                for b in blocks[1:]:
                    if dev_name and dev_name in b:
                        target_block = b
                        break
                    if dev_id and dev_id in b:
                        target_block = b
                        break
                if not target_block and blocks[1:]:
                    target_block = blocks[1]
                if target_block:
                    has_rt = (
                        bool(re.search(r'\b(vk_khr_ray_tracing_pipeline|vk_khr_ray_query|vk_nv_ray_tracing|vk_khr_acceleration_structure)\b', target_block, re.I))
                        or bool(re.search(r'\b(raytracingpipeline|rayquery|accelerationstructure|raytracing|raytracingpositionfetch)\s*=\s*true\b', target_block, re.I))
                    )
                    has_mesh = (
                        bool(re.search(r'\b(vk_ext_mesh_shader|vk_nv_mesh_shader)\b', target_block, re.I))
                        or bool(re.search(r'\b(meshshader|taskshader)\s*=\s*true\b', target_block, re.I))
                    )
            except Exception:
                pass

        has_vulkan       = bool(vk_dev) or vk_data.get("supported", False)
        has_opengl       = bool(gl_data.get("version")) or gl_data.get("supported", False)
        has_egl          = bool(gl_data.get("egl_version")) or gl_data.get("egl_count", 0) > 0
        has_opencl       = has_gpu_opencl
        has_raytracing   = bool(has_rt)
        has_mesh_shaders = bool(has_mesh)
        if hasattr(self, "_api_overview_labels"):
            self._update_api_overview()

        # Helper: build a row of 1–5 fields.
        # Each item is (label, value) or (label, value, live_key).
        def _add_row(parent, *items):
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            row_box.set_hexpand(True)
            row_box.set_margin_start(6)
            row_box.set_margin_end(6)
            for item in items:
                lbl_text = item[0]
                val_text = item[1]
                lk = item[2] if len(item) > 2 else None
                row_box.append(self._make_field_frame(lbl_text, val_text, live_key=lk))
            parent.append(row_box)

        # Helper: section header with optional icon
        def _open_detail_page(page_name: str):
            app = self.app
            if hasattr(app, "set_view_mode"):
                app.set_view_mode("dashboard")
            if hasattr(app, "open_tab"):
                app.open_tab(page_name, gpu_index=gpu.get("card_index", 0))

        def _make_section(title, icon_name=None, fallback_icon_name=None,
                          nav_actions=()) -> Gtk.Box:
            sect_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            sect_box.add_css_class("gpuz-section-box")

            hdr_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            hdr_box.add_css_class("gpuz-section-header")

            if icon_name:
                if icon_name.endswith((".png", ".svg")):
                    try:
                        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_name, 18, 18, True)
                        icon = Gtk.Picture.new_for_pixbuf(pixbuf)
                        icon.set_size_request(18, 18)
                    except GLib.Error:
                        icon = Gtk.Image.new_from_icon_name(
                            fallback_icon_name or "application-x-executable-symbolic"
                        )
                        icon.set_pixel_size(18)
                else:
                    icon = Gtk.Image.new_from_icon_name(icon_name)
                    icon.set_pixel_size(14)
                hdr_box.append(icon)

            hdr = Gtk.Label(label=title)
            hdr.add_css_class("gpuz-section-title")
            hdr.set_halign(Gtk.Align.START)
            hdr.set_hexpand(True)
            hdr_box.append(hdr)
            for nav_label, page_name in nav_actions:
                nav_btn = Gtk.Button(label=nav_label)
                nav_btn.add_css_class("flat")
                nav_btn.add_css_class("gpuz-nav-btn")
                nav_btn.set_valign(Gtk.Align.CENTER)
                nav_btn.connect(
                    "clicked",
                    lambda _button, page=page_name: _open_detail_page(page),
                )
                hdr_box.append(nav_btn)
            sect_box.append(hdr_box)

            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.add_css_class("gpuz-section-sep")
            sect_box.append(sep)

            return sect_box

        def _append_api_section(section_box: Gtk.Widget):
            if not getattr(self, "embedded", False):
                self.card_content_box.append(section_box)

        def _apply_unsupported_state(section_box: Gtk.Box, supported: bool, label: str = "This feature") -> None:
            """When the feature is not detected, remove any field rows so only
            the header and a single not-detected line are shown, matching Summary viewer."""
            if supported:
                return
            # Remove any children except the header box and separator (first 2 children)
            child = section_box.get_first_child()
            if child:
                child = child.get_next_sibling()  # sep
            if child:
                child = child.get_next_sibling()  # first field row, if any
            while child:
                next_sib = child.get_next_sibling()
                section_box.remove(child)
                child = next_sib

            # Single notice line: header and a line feature was not detected
            notice_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            notice_box.set_margin_start(10)
            notice_box.set_margin_end(10)
            notice_box.set_margin_top(8)
            notice_box.set_margin_bottom(8)

            notice = Gtk.Label(label="This feature was not detected on your system.")
            notice.add_css_class("dim-label")
            notice.set_halign(Gtk.Align.START)
            notice_box.append(notice)
            section_box.append(notice_box)

            section_box.set_sensitive(False)
            section_box.set_opacity(0.55)

        if not getattr(self, "embedded", False):
            tech_flow = Gtk.FlowBox()
            tech_flow.add_css_class("gpuz-api-status-row")
            tech_flow.set_halign(Gtk.Align.CENTER)
            tech_flow.set_selection_mode(Gtk.SelectionMode.NONE)
            tech_flow.set_max_children_per_line(8)
            tech_flow.set_min_children_per_line(4)
            tech_flow.set_row_spacing(2)
            tech_flow.set_column_spacing(4)
            tech_flow.set_homogeneous(True)
            tech_flow.set_margin_start(6)
            tech_flow.set_margin_end(6)
            tech_flow.set_margin_top(2)
            tech_flow.set_margin_bottom(2)

            techs = [
                ("Vulkan",        has_vulkan),
                ("Vulkan Video",  has_vulkan_video),
                ("OpenGL",        has_opengl),
                ("EGL",           has_egl),
                ("OpenCL",        has_opencl),
                ("Ray Tracing",   has_raytracing),
                ("Mesh Shaders",  has_mesh_shaders),
            ]

            for name, supported in techs:
                tech_flow.append(self._make_tech_badge(name, supported))
            self.card_content_box.append(tech_flow)

        # ── GPU Hardware Stats ─────────────────────────────────────────
        hw_frame = None
        if not getattr(self, "embedded", False):
            hw_frame = _make_section(
                "GPU Hardware", const.APP_LOGO_PNG,
                fallback_icon_name="video-display-symbolic",
            )

        dev_id_display = f"{v_id.upper()} / {d_id.upper()}" if v_id or d_id else "—"
        driver_val = gpu.get("driver") or vk_dev.get("driver_name") or "—"
        if vk_dev.get("driver_version"):
            driver_val += f"  {vk_dev['driver_version']}"
        bios_val = gpu.get("vbios") or "—"
        bus_interface = (
            f"{gpu.get('pcie_link_width', '')}  @  {gpu.get('pcie_link_speed', '—')}".strip(" @")
            if gpu.get("pcie_link_width") else "—"
        )

        vram_tot = stats.get("mem_total", 0)
        vram_used = stats.get("mem_used", 0)
        if vram_tot > 0:
            vram_disp = f"{vram_used} / {vram_tot} MB"
        elif vram_used is not None and vram_used >= 0:
            vram_disp = f"{vram_used} MB"
        else:
            vram_disp = "—"
        vram_type = stats.get("vram_type") or gpu.get("vram_type") or "—"

        core_clk = f"{stats.get('clock_current', 0)} MHz" if stats.get("clock_current", 0) > 0 else "—"
        boost_clk = f"{stats.get('clock_max', 0)} MHz" if stats.get("clock_max", 0) > 0 else "—"
        vram_clk_used = stats.get("vram_clock", 0)
        vram_clk_total = stats.get("vram_clock_max", 0)
        if vram_clk_used > 0 and vram_clk_total > 0:
            vram_clk_disp = f"{vram_clk_used} / {vram_clk_total} MHz"
        elif vram_clk_used > 0:
            vram_clk_disp = f"{vram_clk_used} MHz"
        elif vram_clk_total > 0:
            vram_clk_disp = f"{vram_clk_total} MHz"
        else:
            vram_clk_disp = "—"

        temp_val = stats.get("temp", 0)
        temp_disp = f"{temp_val} °C" if temp_val is not None and temp_val > 0 else "—"
        power_val = stats.get("power_usage", -1)
        power_disp = f"{power_val} W" if power_val is not None and power_val >= 0 else "—"
        usage_val = stats.get("usage", -1)
        usage_disp = f"{usage_val} %" if usage_val is not None and usage_val >= 0 else "—"
        
        fan_val = stats.get("fan_speed", -1)
        fan_rpm = stats.get("fan_rpm", -1)
        if fan_val is not None and fan_val >= 0 and fan_rpm is not None and fan_rpm > 0:
            fan_disp = f"{fan_val} % ({fan_rpm} RPM)"
        elif fan_val is not None and fan_val >= 0:
            fan_disp = f"{fan_val} %"
        elif fan_rpm is not None and fan_rpm >= 0:
            fan_disp = f"{fan_rpm} RPM"
        else:
            fan_disp = "—"

        gtt_used = stats.get("gtt_used", 0)
        gtt_total = stats.get("gtt_total", 0)
        if gtt_total > 0:
            gtt_disp = f"{gtt_used} / {gtt_total} MB"
        elif gtt_used is not None and gtt_used >= 0:
            gtt_disp = f"{gtt_used} MB"
        else:
            gtt_disp = "—"

        # GPU Hardware – packed into 3–4 fields per row
        if hw_frame is not None:
            _add_row(hw_frame, ("Device ID", dev_id_display),
                                ("Device Type", _clean_device_type(vk_dev.get("device_type", "—"))),
                                ("Driver", driver_val), ("VBIOS", bios_val))
            _add_row(hw_frame, ("PCIe Link", bus_interface),
                                ("VRAM", vram_disp, "hw_vram"), ("GTT Memory", gtt_disp, "hw_gtt"))
            _add_row(hw_frame, ("GPU Usage", usage_disp, "hw_usage"),
                                ("GPU Clock", core_clk, "hw_clock"), ("Boost Clock", boost_clk),
                                ("VRAM Clock", vram_clk_disp, "hw_vram_clock"))
            _add_row(hw_frame, ("Temperature", temp_disp, "hw_temp"),
                                ("Power Draw", power_disp, "hw_power"), ("Fan Speed", fan_disp, "hw_fan"))
            self.card_content_box.append(hw_frame)

        # ── Vulkan ────────────────────────────────────────────────────
        vk_frame = _make_section(
            "Vulkan", const.VULKAN_PNG, fallback_icon_name="image-x-generic-symbolic",
            nav_actions=[("Open Vulkan →", "page1")] if has_vulkan else [],
        )
        vk_api = _clean_version(vk_dev.get("api_version") or vk_data.get("instance_version", "—"))
        vk_inst_ver = _clean_version(vk_data.get("instance_version", "—"))
        vk_drv_name = (vk_dev.get("driver_name") or "—").strip()
        vk_drv_ver  = _clean_version(vk_dev.get("driver_version", "—"))
        vk_drv_info = (vk_dev.get("driver_info") or "—").strip()
        vk_dev_type = _clean_device_type(vk_dev.get("device_type", "—"))
        vk_conform  = (vk_dev.get("conformance_version") or "—").strip()
        vk_vendor_id = (vk_dev.get("vendor_id") or "—").strip()
        vk_device_id = (vk_dev.get("device_id") or "—").strip()
        vk_ext_cnt  = str(vk_dev.get("extensions_count", 0)) if vk_dev.get("extensions_count") else "—"
        vk_fmt_cnt  = str(vk_dev.get("formats_count", 0)) if vk_dev.get("formats_count") else "—"
        vk_mem_types = str(vk_dev.get("memory_types_count", 0)) if vk_dev.get("memory_types_count") else "—"
        vk_mem_heaps = str(vk_dev.get("memory_heaps_count", 0)) if vk_dev.get("memory_heaps_count") else "—"
        vk_queue_fam = str(vk_dev.get("queue_count", 0)) if vk_dev.get("queue_count") else "—"
        vk_inst_ext_cnt = str(vk_data.get("instance_extensions_count", 0)) if vk_data.get("instance_extensions_count") else "—"
        vk_inst_layers_cnt = str(vk_data.get("instance_layers_count", 0)) if vk_data.get("instance_layers_count") else "—"
        vk_pipeline_uuid = (vk_dev.get("pipelineCacheUUID") or "—").strip()
        vk_uuid     = (vk_dev.get("device_uuid") or "—").strip()
        vk_drv_uuid = (vk_dev.get("driver_uuid") or "—").strip()

        # Ray tracing and Mesh shader support (pre-computed)
        vk_rt_str = "Supported" if has_rt else "Not Available"
        vk_mesh_str = "Supported" if has_mesh else "Not Available"

        def _format_video_profile_counts(profile_names, profile_counts, mode):
            if not profile_names:
                return None
            parts = []
            for profile_name in profile_names:
                count = profile_counts.get(profile_name, 0)
                label = f"{profile_name} {mode}"
                if count > 0:
                    label = f"{label} - {count}"
                parts.append(label)
            return "; ".join(parts)

        # Vulkan – 4 fields per row, long UUIDs on their own full-width row
        if has_vulkan:
            _add_row(vk_frame,
                     ("API Version", vk_api), ("Instance Ver.", vk_inst_ver),
                     ("Conformance", vk_conform), ("Device Type", vk_dev_type))
            _add_row(vk_frame,
                     ("Driver Name", vk_drv_name), ("Driver Info", vk_drv_info),
                     ("Driver Ver.", vk_drv_ver))
            _add_row(vk_frame, ("Vendor ID", vk_vendor_id), ("Device ID", vk_device_id))
            _add_row(vk_frame,
                     ("Device Ext.", vk_ext_cnt), ("Device Formats", vk_fmt_cnt),
                     ("Instance Ext.", vk_inst_ext_cnt), ("Instance Layers", vk_inst_layers_cnt))
            _add_row(vk_frame,
                     ("Memory Types", vk_mem_types), ("Memory Heaps", vk_mem_heaps),
                     ("Queue Families", vk_queue_fam),
                     ("Ray Tracing", vk_rt_str), ("Mesh Shaders", vk_mesh_str))
            if vk_pipeline_uuid and vk_pipeline_uuid not in ("—", "-"):
                _add_row(vk_frame, ("Pipeline Cache UUID", vk_pipeline_uuid))
            if vk_uuid and vk_uuid not in ("—", "-"):
                _add_row(vk_frame, ("Device UUID", vk_uuid))
            if vk_drv_uuid and vk_drv_uuid not in ("—", "-"):
                _add_row(vk_frame, ("Driver UUID", vk_drv_uuid))

        _apply_unsupported_state(vk_frame, has_vulkan, "Vulkan")
        _append_api_section(vk_frame)

        # ── Vulkan Video ──────────────────────────────────────────────
        if has_vulkan_video:
            vk_video_frame = _make_section(
                "Vulkan Video",
                const.VULKAN_VIDEO_PNG,
                fallback_icon_name="video-display-symbolic",
                nav_actions=[("Open Vulkan →", "page1")],
            )
            decode_text = _format_video_profile_counts(
                vk_dev.get("video_decode_profiles", []),
                vk_dev.get("video_decode_profile_counts", {}),
                "Decode",
            )
            encode_text = _format_video_profile_counts(
                vk_dev.get("video_encode_profiles", []),
                vk_dev.get("video_encode_profile_counts", {}),
                "Encode",
            )
            if decode_text:
                _add_row(vk_video_frame, ("Video Decode Profiles", decode_text))
            if encode_text:
                _add_row(vk_video_frame, ("Video Encode Profiles", encode_text))
            if not decode_text and not encode_text:
                _add_row(vk_video_frame, ("Supported", "Yes"))
            _append_api_section(vk_video_frame)

        # ── OpenGL & EGL ─────────────────────────────────────────────
        gl_frame = _make_section(
            "OpenGL / EGL", self._resolve_image_path("Egl_logo.png") or const.EGL_PNG,
            fallback_icon_name="applications-engineering-symbolic",
            nav_actions=[("Open EGL →", "page2")]
            if has_opengl or has_egl else [],
        )
        gl_vendor   = gl_data.get("vendor", "—")
        gl_renderer = gl_data.get("renderer", "—")
        gl_version  = gl_data.get("version", "—")
        gl_glsl     = gl_data.get("shading_language_version", "—")
        gl_es_ver   = gl_data.get("es_version", "—")
        egl_version = gl_data.get("egl_version", "—")
        gl_ext_cnt  = str(gl_data.get("extensions_count", 0)) if gl_data.get("extensions_count") else "—"
        egl_ext_cnt = str(gl_data.get("egl_count", 0)) if gl_data.get("egl_count") else "—"
        fbcfg_cnt   = str(gl_data.get("fbconfig_count", 0)) if gl_data.get("fbconfig_count") else "—"
        es_ext_cnt  = str(gl_data.get("es_extensions_count", 0)) if gl_data.get("es_extensions_count") else "—"

        # OpenGL & EGL – related versions and extension counts share rows
        if has_opengl or has_egl:
            _add_row(gl_frame,
                     ("Vendor", gl_vendor), ("Renderer", gl_renderer),
                     ("OpenGL Version", gl_version), ("GLSL Version", gl_glsl),
                     ("GL Extensions", gl_ext_cnt))
            _add_row(gl_frame,
                     ("OpenGL ES", gl_es_ver), ("ES Extensions", es_ext_cnt),
                     ("EGL Version", egl_version), ("EGL Ext.", egl_ext_cnt),
                     ("EGL Configs", fbcfg_cnt))
        _apply_unsupported_state(gl_frame, has_opengl or has_egl, "OpenGL / EGL")
        _append_api_section(gl_frame)

        # ── OpenCL ────────────────────────────────────────────────────
        cl_frame = _make_section(
            "OpenCL", "../Images/OpenCL.svg", fallback_icon_name="system-run-symbolic",
            nav_actions=[("Open OpenCL →", "opencl_page")]
            if has_opencl else [],
        )
        cl_platforms = cl_data.get("platforms", [])
        cl_plat_cnt = str(len(cl_platforms)) if cl_platforms else "0"

        def _populate_cl_device(cl_frame, matched_plat, matched_dev, cl_plat_cnt):
            cl_plat_name = matched_plat.get("name", "—")
            cl_plat_ver  = matched_plat.get("version", "—")
            cl_plat_ext  = str(matched_plat.get("extensions_count", 0)) if matched_plat.get("extensions_count") else "—"
            cl_dev_name  = matched_dev.get("name", "—")
            cl_dev_type  = matched_dev.get("device_type", "—")
            cl_dev_ver   = matched_dev.get("version", "—")
            cl_opencl_c  = matched_dev.get("opencl_c_version", "—")
            cl_cus       = str(matched_dev.get("compute_units", "—"))
            cl_wgs       = str(matched_dev.get("workgroup_size", "—"))
            cl_gmem      = matched_dev.get("global_memory", "—")
            cl_lmem      = matched_dev.get("local_memory", "—")
            cl_clk       = str(matched_dev.get("max_clock", "—"))
            cl_drv_ver   = matched_dev.get("driver_version", "—")
            cl_dev_ext   = str(matched_dev.get("extensions_count", 0)) if matched_dev.get("extensions_count") else "—"
            _add_row(cl_frame,
                     ("Platform", cl_plat_name), ("Platforms", cl_plat_cnt),
                     ("Platform Ver.", cl_plat_ver), ("Plat. Ext.", cl_plat_ext))
            _add_row(cl_frame,
                     ("Device", cl_dev_name), ("Device Type", cl_dev_type),
                     ("Device Ver.", cl_dev_ver), ("OpenCL C", cl_opencl_c))
            _add_row(cl_frame,
                     ("Compute Units", cl_cus), ("Max Workgroup", cl_wgs),
                     ("Global Mem.", cl_gmem), ("Local Mem.", cl_lmem), ("Max Clock", cl_clk))
            _add_row(cl_frame, ("Driver Ver.", cl_drv_ver), ("Dev. Extensions", cl_dev_ext))

        if has_opencl:
            if matched_devices:
                for idx, (matched_plat, matched_dev) in enumerate(matched_devices):
                    if idx > 0:
                        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
                        sep.add_css_class("gpuz-section-sep")
                        cl_frame.append(sep)
                    if len(matched_devices) > 1:
                        inst_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                        inst_box.set_margin_top(2)
                        inst_box.set_margin_bottom(2)
                        inst_lbl = Gtk.Label(label=f"OpenCL Device #{idx + 1} — {matched_plat.get('name', 'Platform')}")
                        inst_lbl.add_css_class("gpuz-frame-label")
                        inst_lbl.set_halign(Gtk.Align.START)
                        inst_box.append(inst_lbl)
                        cl_frame.append(inst_box)
                    _populate_cl_device(cl_frame, matched_plat, matched_dev, cl_plat_cnt)
            else:
                empty_plat = {"name": "—", "version": "—", "extensions_count": 0}
                empty_dev  = {"name": "—", "device_type": "—", "version": "—",
                              "opencl_c_version": "—", "compute_units": "—", "workgroup_size": "—",
                              "global_memory": "—", "local_memory": "—", "max_clock": "—",
                              "driver_version": "—", "extensions_count": 0}
                _populate_cl_device(cl_frame, empty_plat, empty_dev, cl_plat_cnt)
        _apply_unsupported_state(cl_frame, has_opencl, "OpenCL")
        _append_api_section(cl_frame)

    def _make_field_frame(self, label: str, value: str, live_key: str = None, registry: dict = None) -> Gtk.Frame:
        """Create a Classic GTK Frame with the field name embedded in the upper border
        and the content left-justified inside the frame.

        Args:
            label:    Header label text for the frame.
            value:    Initial value text.
            live_key: If set, the value label is registered in
                      ``registry[live_key]`` (defaults to ``self._hw_live_labels``)
                      so that the polling loop can update it in real time.
            registry: Optional target dictionary for live label registration.
        """
        frame = Gtk.Frame()
        frame.add_css_class("gpuz-field-frame")
        frame.set_hexpand(True)

        hdr_lbl = Gtk.Label(label=f" {label} ")
        hdr_lbl.add_css_class("gpuz-frame-label")
        hdr_lbl.set_halign(Gtk.Align.START)
        frame.set_label_widget(hdr_lbl)

        content_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        content_box.add_css_class("gpuz-frame-content")

        clean_val = str(value).strip() if value is not None and str(value).strip() else "—"
        clean_val = re.sub(r'\s+', ' ', clean_val).strip()
        clean_val = re.sub(r'\s*\(\d+\)$', '', clean_val).strip()

        val = Gtk.Label(label=clean_val)
        val.add_css_class("gpuz-frame-value")
        val.set_halign(Gtk.Align.START)
        val.set_xalign(0.0)
        val.set_hexpand(True)
        val.set_selectable(True)
        # Wrap long values only when they exceed the available field frame width
        val.set_wrap(True)
        val.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        if hasattr(Gtk, "NaturalWrapMode") and hasattr(val, "set_natural_wrap_mode"):
            val.set_natural_wrap_mode(Gtk.NaturalWrapMode.NONE)
        val.set_ellipsize(Pango.EllipsizeMode.NONE)
        val.set_max_width_chars(-1)
        val.set_width_chars(-1)
        val.set_tooltip_text(clean_val)
        content_box.append(val)

        copy_btn = Gtk.Button()
        copy_btn.set_icon_name("edit-copy-symbolic")
        copy_btn.add_css_class("flat")
        copy_btn.set_valign(Gtk.Align.CENTER)
        copy_btn.set_tooltip_text("Copy to clipboard")
        copy_btn.set_opacity(0.0)

        def _copy_field_value(_button):
            display = Gdk.Display.get_default()
            if display is not None:
                display.get_clipboard().set(f"{label}: {val.get_label()}")

        copy_btn.connect("clicked", _copy_field_value)
        content_box.append(copy_btn)

        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_args: copy_btn.set_opacity(0.6))
        motion.connect("leave", lambda *_args: copy_btn.set_opacity(0.0))
        frame.add_controller(motion)

        frame.set_child(content_box)

        if live_key is not None:
            target_reg = registry if registry is not None else getattr(self, "_hw_live_labels", None)
            if target_reg is not None:
                target_reg[live_key] = val
            elif registry is None:
                if not hasattr(self, "_hw_live_labels"):
                    self._hw_live_labels = {}
                self._hw_live_labels[live_key] = val

        return frame

    _make_field_cell = _make_field_frame

    def _make_tech_badge(self, name: str, supported: bool) -> Gtk.Widget:
        """Create a compact, non-interactive API support indicator."""
        badge = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        indicator = Gtk.Image.new_from_icon_name(
            "emblem-ok-symbolic" if supported else "window-close-symbolic"
        )
        indicator.add_css_class("gpuz-api-supported" if supported else "gpuz-api-unsupported")
        label = Gtk.Label(label=name)
        label.add_css_class("gpuz-api-checkbox")
        label.add_css_class("gpuz-api-supported" if supported else "gpuz-api-unsupported")
        badge.append(indicator)
        badge.append(label)
        badge.set_tooltip_text(
            f"{name}: {'Supported' if supported else 'Not detected'}"
        )
        return badge

    # -----------------------------------------------------------------------
    # Tab 2: Sensors Telemetry
    # -----------------------------------------------------------------------

    def _build_sensors_tab(self) -> Gtk.Widget:
        sensor_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        sensor_page.add_css_class("gpuz-sensor-page")
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.sensors_scroll = scroll

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.set_margin_start(12)
        content.set_margin_end(12)
        content.set_margin_top(10)
        content.set_margin_bottom(12)

    #    heading = Gtk.Label(label="Live Sensors")
    #    heading.set_xalign(0)
    #    heading.add_css_class("gpuz-section-title")
    #    content.append(heading)

        self._sensor_metric_sections = {}
        for section_key, title, metric_keys, icon_path, fallback_icon_name in (
            (
                "gpu",
                "GPU Stats",
                {
                    "usage", "temperature", "vram_used", "gpu_clock", "vram_clock",
                    "hotspot", "memory_bus", "gtt_used", "power", "fan", "voltage",
                    "gpu_encoder", "gpu_decoder", "gpu_video_engine", "gpu_pcie",
                },
                self._resolve_image_path("GPU_Viewer.png"),
                "video-display-symbolic",
            ),
            (
                "cpu",
                "CPU, RAM & Swap Stats",
                {"cpu_cores", "cpu_temperature", "ram_usage", "swap_usage"},
                None,
                "computer-symbolic",
            ),
            (
                "network",
                "Network Stats",
                {"net_down", "net_up", "net_latency"},
                None,
                "network-wired-symbolic",
            ),
        ):
            section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            section.append(
                self._build_section_heading_row(
                    title,
                    "gpuz-sensor-group-heading",
                    icon_path=icon_path,
                    fallback_icon_name=fallback_icon_name,
                )
            )

            featured_flow = None
            if section_key == "cpu":
                featured_flow = Gtk.FlowBox()
                featured_flow.set_selection_mode(Gtk.SelectionMode.NONE)
                featured_flow.set_homogeneous(True)
                featured_flow.set_min_children_per_line(1)
                featured_flow.set_max_children_per_line(1)
                section.append(featured_flow)

            flow = Gtk.FlowBox()
            flow.set_selection_mode(Gtk.SelectionMode.NONE)
            flow.set_homogeneous(False)
            flow.set_min_children_per_line(1)
            flow.set_max_children_per_line(4 if getattr(self, "embedded", False) else 2)
            flow.set_row_spacing(8)
            flow.set_column_spacing(8)
            section.append(flow)

            empty_label = Gtk.Label(
                label=f"No {title.lower()} readings are currently available"
            )
            empty_label.add_css_class("dim-label")
            empty_label.set_xalign(0)
            section.append(empty_label)
            content.append(section)

            self._sensor_metric_sections[section_key] = {
                "flow": flow,
                "cards": {},
                "featured_flow": featured_flow,
                "featured_cards": {},
                "empty_label": empty_label,
                "metric_keys": metric_keys,
            }

        scroll.set_child(content)
        sensor_page.append(scroll)
        self._update_sensors()
        return sensor_page

    def _build_section_heading_row(
        self,
        title: str,
        heading_class: str,
        icon_path: str = None,
        fallback_icon_name: str = None,
        icon_size: int = 18,
    ) -> Gtk.Widget:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = None
        if icon_path:
            try:
                pixbuf = self._load_header_logo_pixbuf(icon_path, icon_size)
                icon = Gtk.Picture.new_for_pixbuf(pixbuf)
                icon.set_size_request(icon_size, icon_size)
                icon.set_valign(Gtk.Align.CENTER)
            except (GLib.Error, OSError):
                icon = None
        if icon is None and fallback_icon_name:
            icon = Gtk.Image.new_from_icon_name(fallback_icon_name)
            icon.set_pixel_size(icon_size)
            icon.set_valign(Gtk.Align.CENTER)
        if icon is not None:
            row.append(icon)
        heading = Gtk.Label(label=title)
        heading.set_xalign(0)
        heading.add_css_class(heading_class)
        row.append(heading)

        rule = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        rule.add_css_class("gpuz-section-heading-rule")
        rule.set_hexpand(True)
        rule.set_valign(Gtk.Align.CENTER)
        row.append(rule)
        return row

    def _format_live_val(self, val_str: str) -> str:
        """Format live sensor / telemetry string: clean whitespace."""
        clean = re.sub(r'\s+', ' ', str(val_str).strip()) if val_str is not None and str(val_str).strip() else "—"
        clean = re.sub(r'\s*\(\d+\)$', '', clean).strip()
        return clean

    def _set_live_label(self, registry, key, val):
        """Avoid GTK relayout work when a live label has not changed."""
        label = registry.get(key)
        if label is None:
            return
        val = self._format_live_val(val)
        if label.get_label() != val:
            label.set_label(val)

    def _update_sensors(self):
        """Poll telemetry and update values and sparklines."""
        gpu = self._get_current_gpu()
        idx = gpu.get("card_index", 0)
        stats = get_gpu_stats_for_index(idx) or gpu.get("stats", {}) or {}
        self._update_summary_health_metrics(stats)

        # System telemetry
        cpu_usage_str = get_realtime_cpu_usage()
        cpu_temp_val = get_realtime_cpu_temp()
        cpu_core_stats = get_realtime_cpu_core_stats()
        ram_usage_str = get_realtime_ram_usage()
        swap_usage = get_realtime_swap_usage()
        net_down_mbps, net_up_mbps = get_realtime_net_speed()
        gateway_latency_ms = get_realtime_gateway_latency()
        sensor_metrics = self._get_sensor_metric_readings(
            stats,
            cpu_usage_str,
            cpu_temp_val,
            ram_usage_str,
            swap_usage,
            net_down_mbps,
            net_up_mbps,
            cpu_core_stats,
            gateway_latency_ms,
        )
        if hasattr(self, "_sensor_metric_sections"):
            for section_key, section in self._sensor_metric_sections.items():
                section_metrics = {
                    key: metric
                    for key, metric in sensor_metrics.items()
                    if key in section["metric_keys"]
                }
                if section_key == "cpu":
                    featured_metrics = {
                        "cpu_cores": section_metrics["cpu_cores"]
                    } if "cpu_cores" in section_metrics else {}
                    regular_metrics = {
                        key: metric for key, metric in section_metrics.items()
                        if key != "cpu_cores"
                    }
                    self._update_live_metric_cards(
                        section["featured_flow"],
                        section["featured_cards"],
                        None,
                        featured_metrics,
                        card_class="gpuz-sensor-metric-card",
                    )
                    self._update_live_metric_cards(
                        section["flow"],
                        section["cards"],
                        section["empty_label"],
                        regular_metrics,
                        card_class="gpuz-sensor-metric-card",
                    )
                    section["empty_label"].set_visible(not section_metrics)
                    continue
                self._update_live_metric_cards(
                    section["flow"],
                    section["cards"],
                    section["empty_label"],
                    section_metrics,
                    card_class="gpuz-sensor-metric-card",
                )

        # ── Real-time updates for GPU Hardware tab labels ──────────────────
        live = getattr(self, "_hw_live_labels", {})
        if live:
            temp_v = stats.get("temp", 0)
            if "hw_temp" in live:
                val = f"{temp_v} °C" if temp_v is not None and temp_v > 0 else "—"
                self._set_live_label(live, "hw_temp", val)
            pwr_v = stats.get("power_usage", -1)
            if "hw_power" in live:
                val = f"{pwr_v} W" if pwr_v is not None and pwr_v >= 0 else "—"
                self._set_live_label(live, "hw_power", val)
            fan_v = stats.get("fan_speed", -1)
            fan_rpm_v = stats.get("fan_rpm", -1)
            if "hw_fan" in live:
                if fan_v is not None and fan_v >= 0 and fan_rpm_v is not None and fan_rpm_v > 0:
                    val = f"{fan_v} % ({fan_rpm_v} RPM)"
                elif fan_v is not None and fan_v >= 0:
                    val = f"{fan_v} %"
                elif fan_rpm_v is not None and fan_rpm_v >= 0:
                    val = f"{fan_rpm_v} RPM"
                else:
                    val = "—"
                self._set_live_label(live, "hw_fan", val)
            usage_v = stats.get("usage", -1)
            if "hw_usage" in live:
                val = f"{usage_v} %" if usage_v is not None and usage_v >= 0 else "—"
                self._set_live_label(live, "hw_usage", val)
            vram_tot_v = stats.get("mem_total", 0)
            vram_used_v = stats.get("mem_used", 0)
            if "hw_vram" in live:
                if vram_tot_v > 0:
                    val = f"{vram_used_v} / {vram_tot_v} MB"
                elif vram_used_v is not None and vram_used_v >= 0:
                    val = f"{vram_used_v} MB"
                else:
                    val = "—"
                self._set_live_label(live, "hw_vram", val)
            gtt_u = stats.get("gtt_used", 0)
            gtt_t = stats.get("gtt_total", 0)
            if "hw_gtt" in live:
                if gtt_t > 0:
                    val = f"{gtt_u} / {gtt_t} MB"
                elif gtt_u is not None and gtt_u >= 0:
                    val = f"{gtt_u} MB"
                else:
                    val = "—"
                self._set_live_label(live, "hw_gtt", val)
            clk_v = stats.get("clock_current", 0)
            if "hw_clock" in live:
                val = f"{clk_v} MHz" if clk_v and clk_v > 0 else "—"
                self._set_live_label(live, "hw_clock", val)
            vram_clk_used_v = stats.get("vram_clock", 0)
            vram_clk_total_v = stats.get("vram_clock_max", 0)
            if vram_clk_used_v > 0 and vram_clk_total_v > 0:
                vram_clk_val = f"{vram_clk_used_v} / {vram_clk_total_v} MHz"
            elif vram_clk_used_v > 0:
                vram_clk_val = f"{vram_clk_used_v} MHz"
            elif vram_clk_total_v > 0:
                vram_clk_val = f"{vram_clk_total_v} MHz"
            else:
                vram_clk_val = "—"
            if "hw_vram_clock" in live:
                self._set_live_label(live, "hw_vram_clock", vram_clk_val)
            if "hw_mem_clock" in live:
                self._set_live_label(live, "hw_mem_clock", vram_clk_val)

        # ── Real-time updates for System tab labels ──────────────────────
        sys_live = getattr(self, "_sys_live_labels", {})
        if sys_live:
            if "sys_cpu_usage" in sys_live:
                val = cpu_usage_str if cpu_usage_str else "—"
                self._set_live_label(sys_live, "sys_cpu_usage", val)
            if "sys_cpu_temp" in sys_live:
                val = f"{cpu_temp_val} °C" if cpu_temp_val and cpu_temp_val > 0 else "—"
                self._set_live_label(sys_live, "sys_cpu_temp", val)
            if "sys_ram_usage" in sys_live:
                val = ram_usage_str if ram_usage_str else "—"
                self._set_live_label(sys_live, "sys_ram_usage", val)
            if "sys_swap_usage" in sys_live:
                val = swap_usage if swap_usage else "—"
                self._set_live_label(sys_live, "sys_swap_usage", val)
            if "sys_uptime" in sys_live:
                try:
                    with open("/proc/uptime", "r") as f:
                        upt = float(f.readline().split()[0])
                        m, s = divmod(upt, 60)
                        h, m = divmod(m, 60)
                        d, h = divmod(h, 24)
                        parts = []
                        if d > 0: parts.append(f"{int(d)}d")
                        if h > 0: parts.append(f"{int(h)}h")
                        if m > 0: parts.append(f"{int(m)}m")
                        if not parts: parts.append(f"{int(s)}s")
                        self._set_live_label(sys_live, "sys_uptime", " ".join(parts))
                except Exception:
                    pass

    # -----------------------------------------------------------------------
    # System Overview Cards
    # -----------------------------------------------------------------------

    def _refresh_system_overview_cards(self):
        """Refresh the System cards at the end of the Summary overview."""
        flow = self._system_overview_flow
        child = flow.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            flow.remove(child)
            child = next_child

        if not hasattr(self, "_sys_live_labels"):
            self._sys_live_labels = {}
        else:
            self._sys_live_labels.clear()

        sys_data = self.summary_data.get("system", {}) or {}

        os_str = sys_data.get("os", "")
        distro_logo_path = self._get_distro_logo_path(os_str)

        def _make_system_card(title, icon_name, fields, use_distro_logo=False):
            card = Gtk.Frame()
            card.add_css_class("summary-card")
            card.add_css_class("summary-hero-card")
            card.set_hexpand(True)

            card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            card.set_child(card_box)

            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            header.add_css_class("summary-card-header")

            icon = None
            if use_distro_logo and distro_logo_path and os.path.exists(distro_logo_path):
                try:
                    pixbuf = self._load_header_logo_pixbuf(distro_logo_path, 20)
                    icon = Gtk.Picture.new_for_pixbuf(pixbuf)
                    icon.set_size_request(20, 20)
                    icon.set_valign(Gtk.Align.CENTER)
                except (GLib.Error, OSError):
                    icon = None
            if icon is None:
                icon = Gtk.Image.new_from_icon_name(icon_name)
                icon.set_pixel_size(20)
                icon.set_valign(Gtk.Align.CENTER)
            header.append(icon)

            title_label = Gtk.Label(label=title)
            title_label.add_css_class("summary-card-title")
            title_label.set_halign(Gtk.Align.START)
            title_label.set_hexpand(True)
            title_label.set_wrap(True)
            header.append(title_label)
            card_box.append(header)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            separator.add_css_class("summary-card-sep")
            card_box.append(separator)

            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            body.add_css_class("summary-card-body")
            card_box.append(body)

            for field in fields:
                label_text, value = field[:2]
                live_key = field[2] if len(field) > 2 else None
                clean_value = (
                    str(value).strip()
                    if value is not None and str(value).strip()
                    else "—"
                )
                if clean_value in ("—", "-", "N/A") and not live_key:
                    continue

                row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                row.set_margin_top(3)
                row.set_margin_bottom(3)

                label = Gtk.Label(label=label_text)
                label.add_css_class("gpuz-system-row-title")
                label.set_halign(Gtk.Align.START)
                label.set_wrap(True)
                row.append(label)

                value_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
                connector = Gtk.Label(label="└─")
                connector.add_css_class("dim-label")
                connector.set_halign(Gtk.Align.START)
                value_row.append(connector)

                value_label = Gtk.Label(label=clean_value)
                value_label.add_css_class("gpuz-system-row-value")
                value_label.set_halign(Gtk.Align.START)
                value_label.set_xalign(0)
                value_label.set_hexpand(True)
                value_label.set_wrap(True)
                value_label.set_selectable(True)
                value_label.set_tooltip_text(clean_value)
                value_row.append(value_label)
                row.append(value_row)
                body.append(row)

                if live_key:
                    self._sys_live_labels[live_key] = value_label

            flow.append(card)

        def _combine_optional_values(first, second):
            values = [
                str(value).strip()
                for value in (first, second)
                if value is not None and str(value).strip() not in ("", "—", "-", "N/A")
            ]
            if len(values) == 2:
                return f"{values[0]} ({values[1]})"
            return values[0] if values else "—"

        hardware_model = sys_data.get("hardware_model", "—")
        bios_info = _combine_optional_values(
            sys_data.get("bios_version"), sys_data.get("bios_date")
        )
        desktop_session = _combine_optional_values(
            sys_data.get("desktop"), sys_data.get("windowing")
        )

        _make_system_card(
            "System & Firmware",
            "computer-symbolic",
            [
                ("Operating System", os_str),
                ("Kernel", sys_data.get("kernel", "—")),
                ("Desktop / Session", desktop_session),
                ("Hostname", sys_data.get("hostname", "—")),
                ("Uptime", sys_data.get("uptime", "—"), "sys_uptime"),
                ("Hardware Model", hardware_model),
                ("BIOS Info", bios_info),
            ],
            use_distro_logo=True,
        )

        cpu_name = sys_data.get("cpu", "—")
        cpu_u = get_realtime_cpu_usage()
        cpu_t = get_realtime_cpu_temp()
        cpu_t_disp = f"{cpu_t} °C" if cpu_t and cpu_t > 0 else "—"
        cpu_cache = sys_data.get("cpu_cache", "—")
        cpu_boost = sys_data.get("cpu_boost", "—")
        cpu_virt = sys_data.get("virtualization", "—")
        _make_system_card(
            "Processor",
            "cpu-symbolic",
            [
                ("Processor", cpu_name),
                ("Architecture", sys_data.get("architecture", "—")),
                ("Cores / Threads", sys_data.get("cpu_cores_threads", "—")),
                ("Frequency Boost", cpu_boost),
                ("Virtualization", cpu_virt),
                ("CPU Cache", cpu_cache),
                ("CPU Load", cpu_u, "sys_cpu_usage"),
                ("CPU Temperature", cpu_t_disp, "sys_cpu_temp"),
            ],
        )

        _make_system_card(
            "Memory & Storage",
            "drive-harddisk-symbolic",
            [
                ("Total RAM", sys_data.get("ram", "—")),
                ("RAM Usage", get_realtime_ram_usage(), "sys_ram_usage"),
                ("Swap Usage", get_realtime_swap_usage(), "sys_swap_usage"),
                ("Disk Capacity", sys_data.get("disk_capacity", "—")),
                ("Hard Drives", sys_data.get("hard_drives", "—")),
                ("Display", sys_data.get("display", "—")),
            ],
        )

    # -----------------------------------------------------------------------
    # GPU Selector
    # -----------------------------------------------------------------------

    def _build_gpu_selector_bar(self) -> Gtk.Widget:
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.set_halign(Gtk.Align.CENTER)
        compact_summary = self.embedded and not self.sensor_only
        bar.set_margin_top(8 if compact_summary else 16)
        bar.set_margin_bottom(2 if compact_summary else 8)

        self.gpu_selector_logo = Gtk.Image()
        self.gpu_selector_logo.set_pixel_size(38)
        self.gpu_selector_logo.set_valign(Gtk.Align.CENTER)
        bar.append(self.gpu_selector_logo)

        gpu_labels = [self._get_gpu_display_name(g) for g in self.gpus]
        if not gpu_labels:
            gpu_labels = ["Default Graphics"]

        str_list = Gtk.StringList.new(gpu_labels)
        self.gpu_dropdown = Gtk.DropDown.new(str_list, None)
        self.gpu_dropdown.set_selected(self.selected_gpu_idx)
        self.gpu_dropdown.connect("notify::selected", self._on_gpu_selected)

        self.gpu_dropdown.set_valign(Gtk.Align.CENTER)
        bar.append(self.gpu_dropdown)

        self._update_gpu_selector_logo()

        return bar

    def _build_summary_health_strip(self) -> Gtk.Widget:
        strip = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        strip.set_margin_start(12)
        strip.set_margin_end(12)
        strip.set_margin_top(2)
        strip.set_margin_bottom(4)

        strip.append(
            self._build_section_heading_row(
                "GPU Live Statistics",
                "gpuz-summary-health-heading",
                icon_path=self._resolve_image_path("GPU_Viewer.png"),
                fallback_icon_name="video-display-symbolic",
            )
        )

        self._summary_health_flow = Gtk.FlowBox()
        self._summary_health_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._summary_health_flow.set_homogeneous(True)
        self._summary_health_flow.set_min_children_per_line(1)
        self._summary_health_flow.set_max_children_per_line(3)
        self._summary_health_flow.set_row_spacing(8)
        self._summary_health_flow.set_column_spacing(8)
        strip.append(self._summary_health_flow)

        self._summary_health_empty_label = Gtk.Label(
            label="No live GPU sensors are currently available"
        )
        self._summary_health_empty_label.add_css_class("dim-label")
        self._summary_health_empty_label.set_xalign(0)
        strip.append(self._summary_health_empty_label)

        gpu = self._get_current_gpu()
        stats = get_gpu_stats_for_index(gpu.get("card_index", 0)) or gpu.get("stats", {}) or {}
        self._update_summary_health_metrics(stats)
        return strip

    def _create_overview_group_section(self, group_key: str, title: str, logo_filename: str, metrics: list[dict]) -> Gtk.Box:
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        section.append(
            self._build_section_heading_row(
                title,
                "gpuz-api-overview-group-heading",
                icon_path=self._resolve_image_path(logo_filename),
            )
        )

        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(True)
        flow.set_min_children_per_line(3)
        flow.set_max_children_per_line(3)
        flow.set_row_spacing(8)
        flow.set_column_spacing(8)
        self._api_overview_labels[group_key] = {}
        self._api_overview_flows[group_key] = flow
        self._api_overview_sections[group_key] = section

        for item in metrics:
            flow.append(self._create_api_overview_card(group_key, item))

        section.append(flow)
        return section

    def _build_api_overview(self) -> Gtk.Widget:
        self._api_overview_labels = {}
        self._api_overview_flows = {}
        self._api_overview_sections = {}
        values = self._get_api_overview_values()
        overview = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        overview.set_margin_start(6)
        overview.set_margin_end(6)
        overview.set_margin_top(4)
        overview.set_margin_bottom(4)

        group_titles = [
            ("vulkan", "Vulkan Overview", "Vulkan.png"),
            ("opengl", "OpenGL / OpenGL ES / EGL Overview", "OpenGL.png"),
            ("opencl", "OpenCL Overview", "OpenCL.svg"),
            ("vulkan_video", "Vulkan Video Overview", "Vulkan-Video.png"),
        ]
        if self._is_vaapi_available() and "vaapi" in values:
            group_titles.append(("vaapi", "VA-API Overview", "vdpauinfo.png"))

        for group_key, title, logo_filename in group_titles:
            section = self._create_overview_group_section(
                group_key, title, logo_filename, values[group_key]
            )
            overview.append(section)

        system_section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._system_overview_section = system_section
        system_section.add_css_class("gpuz-system-overview")
        system_section.append(
            self._build_section_heading_row(
                "System Overview",
                "gpuz-api-overview-group-heading",
                fallback_icon_name="computer-symbolic",
                icon_size=20,
            )
        )

        self._system_overview_flow = Gtk.FlowBox()
        self._system_overview_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._system_overview_flow.set_homogeneous(True)
        self._system_overview_flow.set_min_children_per_line(3)
        self._system_overview_flow.set_max_children_per_line(3)
        self._system_overview_flow.set_row_spacing(8)
        self._system_overview_flow.set_column_spacing(8)
        self._system_overview_flow.set_hexpand(True)
        system_section.append(self._system_overview_flow)
        overview.append(system_section)
        self._refresh_system_overview_cards()

        self._api_overview_content = overview
        self.card_content_box.prepend(overview)
        return self.view_stack

    def _create_api_overview_card(
        self, group_key: str, item: dict
    ) -> Gtk.Widget:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.add_css_class("gpuz-api-overview-card")
        card.add_css_class(f"gpuz-api-overview-card-{group_key}")
        card.set_hexpand(True)

        title_label = Gtk.Label(label=item["title"])
        title_label.set_xalign(0)
        title_label.add_css_class("gpuz-summary-health-title")
        value_label = Gtk.Label(label=item["value"])
        value_label.set_xalign(0)
        value_label.set_wrap(True)
        value_label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        value_label.add_css_class("gpuz-api-overview-value")
        detail_label = Gtk.Label(label=item["detail"])
        detail_label.set_xalign(0)
        detail_label.set_wrap(True)
        detail_label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        detail_label.add_css_class("gpuz-api-overview-detail")
        card.append(title_label)
        card.append(value_label)
        card.append(detail_label)
        self._api_overview_labels[group_key][item["key"]] = {
            "value": value_label,
            "detail": detail_label,
        }
        return card

    def _get_vaapi_device_for_gpu(self, gpu: dict | None = None) -> dict | None:
        summary_data = getattr(self, "summary_data", None) or {}
        va_data = summary_data.get("vaapi", {}) or {}
        if not va_data.get("supported"):
            return None

        va_devices = va_data.get("devices")
        if va_devices:
            from VaapiViewer import match_vaapi_device_for_gpu
            target_gpu = gpu if gpu is not None else self._get_current_gpu()
            return match_vaapi_device_for_gpu(va_devices, target_gpu)

        if (
            va_data.get("api_version")
            or va_data.get("driver_version")
            or va_data.get("decode_codecs")
            or va_data.get("encode_codecs")
        ):
            return va_data
        return None

    def _is_vaapi_available(self) -> bool:
        return bool(self._get_vaapi_device_for_gpu())

    def _get_api_overview_values(self) -> dict:
        vk_data = self.summary_data.get("vulkan", {}) or {}
        video_data = self.summary_data.get("vulkan_video", {}) or {}
        gl_data = self.summary_data.get("opengl", {}) or {}
        cl_data = self.summary_data.get("opencl", {}) or {}
        gpu = self._get_current_gpu()
        va_dev = self._get_vaapi_device_for_gpu(gpu) or {}
        vk_dev = self._get_vulkan_device(
            gpu.get("vendor_id", ""), gpu.get("device_id", "")
        ) or {}
        cl_matches = self._get_all_opencl_devices_for_gpu(gpu)
        platforms = cl_data.get("platforms", []) or []

        def metric(key, title, value, detail=""):
            return {
                "key": key,
                "title": title,
                "value": str(value) if value not in (None, "") else "—",
                "detail": str(detail) if detail not in (None, "") else "",
            }

        vk_exts = [ext.lower() for ext in (vk_dev.get("extensions") or [])]
        has_ray_tracing = vk_dev.get("has_ray_tracing")
        if has_ray_tracing is None:
            has_ray_tracing = any(
                "ray_tracing" in ext or "ray_query" in ext or "acceleration_structure" in ext
                for ext in vk_exts
            )
        has_mesh_shader = vk_dev.get("has_mesh_shader")
        if has_mesh_shader is None:
            has_mesh_shader = any("mesh_shader" in ext for ext in vk_exts)
        vk_supported = bool(vk_dev) or bool(vk_data.get("supported"))
        vk_version = _clean_version(
            vk_dev.get("api_version") or vk_data.get("instance_version", "")
        )
        vk_device_name = (
            (vk_dev.get("name") or gpu.get("card_name") or gpu.get("name") or "Available")
            if vk_supported else "Not detected"
        )
        vk_device_type = (
            _clean_device_type(vk_dev.get("device_type", ""))
            if vk_supported else "Not detected"
        )
        vk_driver = vk_dev.get("driver_name") or vk_dev.get("driver_info") or "—"
        vk_driver_version = _clean_version(vk_dev.get("driver_version", ""))
        driver_info = (vk_dev.get("driver_info") or "").strip()
        device_uuid = (vk_dev.get("device_uuid") or "").strip()
        driver_uuid = (vk_dev.get("driver_uuid") or "").strip()
        vendor_id = str(vk_dev.get("vendor_id") or gpu.get("vendor_id") or "").strip()
        device_id = str(vk_dev.get("device_id") or gpu.get("device_id") or "").strip()
        pipeline_cache_uuid = (vk_dev.get("pipelineCacheUUID") or "").strip()
        memory_types = vk_dev.get("memory_types_count", 0) or 0
        memory_heaps = vk_dev.get("memory_heaps_count", 0) or 0
        queue_families = vk_dev.get("queue_count", 0) or 0
        device_extensions = vk_dev.get("extensions_count", 0) or 0
        device_formats = vk_dev.get("formats_count", 0) or 0
        instance_extensions = vk_data.get("instance_extensions_count", 0) or 0
        instance_layers = vk_data.get("instance_layers_count", 0) or 0

        decode_profiles = vk_dev.get("video_decode_profiles", []) or []
        encode_profiles = vk_dev.get("video_encode_profiles", []) or []
        video_supported = bool(
            decode_profiles or encode_profiles or video_data.get("profiles")
            or video_data.get("supported")
        )
        gl_version = gl_data.get("version") or ""
        egl_version = gl_data.get("egl_version") or ""
        es_version = gl_data.get("es_version") or ""
        glsl_version = gl_data.get("shading_language_version") or ""
        gl_extensions_count = gl_data.get("extensions_count", 0) or 0
        es_extensions_count = gl_data.get("es_extensions_count", 0) or 0
        egl_extensions_count = gl_data.get("egl_count", 0) or 0
        egl_config_count = gl_data.get("fbconfig_count", 0) or 0
        gl_available = bool(gl_version or egl_version or gl_data.get("supported"))
        def display_value(value):
            return str(value) if value not in (None, "") else "—"

        def display_count(value):
            return str(value) if value else "—"

        opencl_metrics = []
        for idx, (platform, device) in enumerate(cl_matches, start=1):
            platform_detail = "\n".join((
                f"Platform Version: {display_value(platform.get('version'))}",
                f"Platform Extensions: "
                f"{display_count(platform.get('extensions_count', 0))}",
            ))
            opencl_metrics.append(
                metric(
                    f"platform_{idx}", "Platform",
                    display_value(platform.get("name")),
                    platform_detail,
                )
            )
            device_field_values = (
                ("Device Type", device.get("device_type")),
                ("Device Extensions", display_count(
                    device.get("extensions_count", 0)
                )),
                ("Device Profile", device.get("device_profile")),
                ("Conformance", device.get("conformance_test")),
                ("Driver", device.get("driver_version")),
                ("Device OpenCL Version", device.get("version")),
            )
            device_detail_fields = [
                f"{label}: {display_value(value)}"
                for label, value in device_field_values
                if value not in (None, "")
            ]
            opencl_metrics.append(
                metric(
                    f"device_{idx}", "Device",
                    display_value(device.get("name")),
                    "\n".join(device_detail_fields),
                )
            )
            memory_fields = (
                ("OpenCL C", device.get("opencl_c_version")),
                ("OpenCL C Features", display_count(
                    device.get("opencl_c_features_count", 0)
                )),
                ("Compute Units", device.get("compute_units")),
                ("Max Workgroup", device.get("workgroup_size")),
                ("Max Clock", device.get("max_clock")),
                ("Unified Memory", device.get("unified_memory")),
            )
            memory_feature_details = [
                f"{label}: {display_value(value)}"
                for label, value in memory_fields
                if value not in (None, "")
            ]
            memory_detail_fields = [
                f"Local: {display_value(device.get('local_memory'))}",
                *memory_feature_details,
            ]
            opencl_metrics.append(
                metric(
                    f"memory_{idx}", "Memory & Specs",
                    f"Global: {display_value(device.get('global_memory'))}",
                    "\n".join(memory_detail_fields),
                )
            )

        if not opencl_metrics:
            opencl_metrics = [
                metric("platform_1", "Platform", "Not detected"),
                metric(
                    "device_1", "Device",
                    "No matching GPU device" if platforms else "Not detected",
                ),
                metric("memory_1", "Memory & Specs", "—"),
            ]
        video_decode_counts = vk_dev.get("video_decode_profile_counts", {}) or {}
        video_encode_counts = vk_dev.get("video_encode_profile_counts", {}) or {}
        all_video_profiles = (
            vk_dev.get("video_profiles", [])
            or video_data.get("profiles", [])
        )
        video_profile_detail = (
            f"Profiles: {', '.join(all_video_profiles)}"
            if all_video_profiles else ""
        )
        def video_profile_card_value(profiles):
            return ", ".join(profiles) if profiles else "Not detected"

        def video_profile_card_detail(profiles, counts):
            return "\n".join(
                f"{profile}: {counts[profile]} profile(s)"
                for profile in profiles
                if counts.get(profile)
            )
        vk_version_details = []
        instance_version = _clean_version(vk_data.get("instance_version", ""))
        conformance_version = (vk_dev.get("conformance_version") or "").strip()
        if conformance_version:
            vk_version_details.append(f"Conformance {conformance_version}")

        return {
            "vulkan": [
                metric(
                    "version", "API Version",
                    vk_version if vk_version != "—" else (
                        "Supported" if vk_supported else "Not detected"
                    ),
                    "\n".join(vk_version_details),
                ),
                metric(
                    "device", "Device", vk_device_name,
                    "\n".join(
                        value for value in (
                            vk_device_type if vk_device_type != "Not detected" else "",
                            f"UUID: {device_uuid}" if device_uuid not in ("", "—", "-") else "",
                            f"Vendor ID: {vendor_id}" if vendor_id not in ("", "—", "-") else "",
                            f"Device ID: {device_id}" if device_id not in ("", "—", "-") else "",
                            (
                                f"Pipeline Cache UUID: {pipeline_cache_uuid}"
                                if pipeline_cache_uuid not in ("", "—", "-") else ""
                            ),
                        )
                        if value
                    ),
                ),
                metric(
                    "instances", "Instances",
                    instance_version,
                    "\n".join(
                        f"{label}: {count}"
                        for label, count in (
                            ("Extensions", instance_extensions),
                            ("Layers", instance_layers),
                        )
                        if count
                    ),
                ),
                metric(
                    "driver", "Driver", vk_driver,
                    "\n".join(
                        value for value in (
                            vk_driver_version if vk_driver_version != "—" else "",
                            f"UUID: {driver_uuid}" if driver_uuid not in ("", "—", "-") else "",
                            f"Info: {driver_info}" if driver_info not in ("", "—", "-") else "",
                        )
                        if value
                    ),
                ),
                metric(
                    "memory_queues", "Memory, Queues, Formats & Extensions",
                    f"Memory Types: {memory_types}" if memory_types else "—",
                    "\n".join(
                        value for value in (
                            f"Memory Heaps: {memory_heaps}" if memory_heaps else "",
                            f"Queue Families: {queue_families}" if queue_families else "",
                            *(
                                [f"Device Extensions: {device_extensions}"]
                                if device_extensions else []
                            ),
                            *(
                                [f"Device Formats: {device_formats}"]
                                if device_formats else []
                            ),
                        )
                        if value
                    ),
                ),
                metric(
                    "features", "Features",
                    f"Ray Tracing: {'Supported' if has_ray_tracing else 'Not detected'}",
                    "\n".join(
                        value for value in (
                            f"Mesh Shaders: {'Supported' if has_mesh_shader else 'Not detected'}",
                        )
                        if value
                    ),
                ),
            ],
            "opengl": [
                metric(
                    "renderer", "Renderer",
                    gl_data.get("renderer", "—"),
                    f"Vendor: {gl_data.get('vendor') or '—'}",
                ),
                metric(
                    "opengl_version", "OpenGL / OpenGL ES Version",
                    gl_version or ("Supported" if gl_available else "Not detected"),
                    "\n".join((
                        f"GLSL Version: {glsl_version or '—'}",
                        f"Extensions: {gl_extensions_count or '—'}",
                        f"OpenGL ES Version: {es_version or '—'}",
                        f"ES Extensions: {es_extensions_count or '—'}",
                    )),
                ),
                metric(
                    "egl_version", "EGL Version",
                    egl_version or ("Supported" if gl_available else "Not detected"),
                    "\n".join((
                        f"Extensions: {egl_extensions_count or '—'}",
                        f"Configurations: {egl_config_count or '—'}",
                    )),
                ),
            ],
            "opencl": opencl_metrics,
            "vulkan_video": [
                metric(
                    "status", "Status",
                    "Supported" if video_supported else "Not detected",
                    video_profile_detail,
                ),
                metric(
                    "decode_profiles", "Decode Profiles",
                    video_profile_card_value(decode_profiles),
                    video_profile_card_detail(decode_profiles, video_decode_counts),
                ),
                metric(
                    "encode_profiles", "Encode Profiles",
                    video_profile_card_value(encode_profiles),
                    video_profile_card_detail(encode_profiles, video_encode_counts),
                ),
            ],
            "vaapi": [
                metric(
                    "status", "VA-API Version",
                    va_dev.get("api_version") or ("Supported" if va_dev else "Not detected"),
                    va_dev.get("driver_version") or "",
                ),
                metric(
                    "decode_codecs", "Decode Codecs",
                    ", ".join(va_dev.get("decode_codecs") or []) or "None",
                    "",
                ),
                metric(
                    "encode_codecs", "Encode Codecs",
                    ", ".join(va_dev.get("encode_codecs") or []) or "None",
                    "",
                ),
            ],
        }

    def _update_api_overview(self):
        values = self._get_api_overview_values()
        vaapi_available = self._is_vaapi_available()
        vaapi_section = getattr(self, "_api_overview_sections", {}).get("vaapi")
        if vaapi_available and vaapi_section is None and getattr(self, "_api_overview_content", None) is not None:
            vaapi_section = self._create_overview_group_section(
                "vaapi", "VA-API Overview", "vdpauinfo.png", values.get("vaapi", [])
            )
            overview = self._api_overview_content
            system_section = getattr(self, "_system_overview_section", None)
            vk_video_section = self._api_overview_sections.get("vulkan_video")
            if vk_video_section is not None and hasattr(overview, "insert_child_after"):
                overview.insert_child_after(vaapi_section, vk_video_section)
            else:
                overview.append(vaapi_section)
        elif vaapi_section is not None:
            vaapi_section.set_visible(vaapi_available)

        for group_key, metrics in values.items():
            if group_key not in self._api_overview_labels:
                continue
            labels = self._api_overview_labels[group_key]
            if labels.keys() != {item["key"] for item in metrics}:
                flow = self._api_overview_flows[group_key]
                child = flow.get_first_child()
                while child:
                    next_child = child.get_next_sibling()
                    flow.remove(child)
                    child = next_child
                labels.clear()
                for item in metrics:
                    flow.append(self._create_api_overview_card(group_key, item))
                continue

            for item in metrics:
                item_labels = labels[item["key"]]
                item_labels["value"].set_label(item["value"])
                item_labels["detail"].set_label(item["detail"])

    @staticmethod
    def _get_gpu_sensor_metric_readings(stats: dict) -> dict:
        metrics = {}

        def add(key, title, value, detail, gauge_type, graph_value=None):
            metrics[key] = {
                "title": title,
                "value": value,
                "detail": detail,
                "gauge_type": gauge_type,
                "graph_value": graph_value,
            }

        usage = stats.get("usage")
        if usage is not None and usage >= 0:
            add("usage", "GPU Load", f"{usage:g} %", "", "usage", min(float(usage), 100))

        temperature = stats.get("temp")
        if temperature is not None and temperature > 0:
            add(
                "temperature",
                "Temperature",
                f"{temperature:g} °C",
                "",
                "temp",
                min(float(temperature) / 110 * 100, 100),
            )

        vram_used = stats.get("mem_used")
        vram_total = stats.get("mem_total") or 0
        if vram_used is not None and vram_used >= 0 and (vram_total > 0 or vram_used > 0):
            vram_detail = f"of {vram_total:,.0f} MB" if vram_total > 0 else "Total unavailable"
            vram_graph = (
                min(max(float(vram_used) / vram_total * 100, 0), 100)
                if vram_total > 0
                else None
            )
            add(
                "vram_used",
                "VRAM Used",
                f"{vram_used:,.0f} MB",
                vram_detail,
                "vram",
                vram_graph,
            )

        for key, title, current_key, maximum_key, gauge_type in (
            ("gpu_clock", "GPU Clock", "clock_current", "clock_max", "clock"),
            ("vram_clock", "VRAM Clock", "vram_clock", "vram_clock_max", "vram_clock"),
        ):
            current = stats.get(current_key)
            maximum = stats.get(maximum_key) or 0
            if current is not None and current > 0:
                graph_value = min(float(current) / maximum * 100, 100) if maximum > 0 else None
                detail = f"of {maximum:g} MHz" if maximum > 0 else ""
                add(key, title, f"{current:g} MHz", detail, gauge_type, graph_value)

        hotspot = stats.get("temp_hotspot")
        if hotspot is not None and hotspot > 0:
            add(
                "hotspot",
                "GPU Hotspot",
                f"{hotspot:g} °C",
                "",
                "temp_hotspot",
                min(float(hotspot) / 120 * 100, 100),
            )

        memory_busy = stats.get("mem_busy")
        if memory_busy is not None and memory_busy >= 0:
            add(
                "memory_bus",
                "Memory Bus Load",
                f"{memory_busy:g} %",
                "",
                "mem_busy",
                min(float(memory_busy), 100),
            )

        gtt_used = stats.get("gtt_used")
        gtt_total = stats.get("gtt_total") or 0
        if gtt_used is not None and gtt_used >= 0 and (gtt_total > 0 or gtt_used > 0):
            gtt_detail = f"of {gtt_total:,.0f} MB" if gtt_total > 0 else "Total unavailable"
            gtt_graph = (
                min(max(float(gtt_used) / gtt_total * 100, 0), 100)
                if gtt_total > 0
                else None
            )
            add(
                "gtt_used",
                "Shared Memory",
                f"{gtt_used:,.0f} MB",
                gtt_detail,
                "gtt",
                gtt_graph,
            )

        power = stats.get("power_usage")
        if power is not None and power >= 0:
            add(
                "power",
                "Power",
                f"{power:g} W",
                "",
                "power",
                min(float(power) / 300 * 100, 100),
            )

        fan_speed = stats.get("fan_speed")
        fan_rpm = stats.get("fan_rpm")
        if (fan_speed is not None and fan_speed >= 0) or (fan_rpm is not None and fan_rpm > 0):
            if fan_speed is not None and fan_speed >= 0:
                fan_value = f"{fan_speed:g} %"
                fan_graph = min(float(fan_speed), 100)
            else:
                fan_value = f"{fan_rpm:g} RPM"
                fan_graph = None
            fan_detail = f"{fan_rpm:g} RPM" if fan_rpm is not None and fan_rpm > 0 and fan_graph is not None else ""
            add("fan", "Fan Speed", fan_value, fan_detail, "fan", fan_graph)

        voltage = stats.get("voltage")
        if voltage is not None and voltage > 0:
            add(
                "voltage",
                "Voltage",
                f"{voltage:g} V",
                "",
                "voltage",
                min(float(voltage) / 2 * 100, 100),
            )

        for stat_key, metric_key, title in (
            ("encoder_usage", "gpu_encoder", "Video Encoder"),
            ("decoder_usage", "gpu_decoder", "Video Decoder"),
            ("video_engine_usage", "gpu_video_engine", "Video Engine"),
        ):
            engine_usage = stats.get(stat_key)
            if engine_usage is not None and engine_usage >= 0:
                add(
                    metric_key,
                    title,
                    f"{engine_usage:g} %",
                    "",
                    "usage",
                    min(float(engine_usage), 100),
                )

        link_speed = stats.get("pcie_link_speed")
        link_width = stats.get("pcie_link_width")
        if link_speed or link_width:
            current_link = " ".join(
                value for value in (
                    str(link_speed).strip() if link_speed else "",
                    f"x{link_width}" if link_width else "",
                ) if value
            )
            max_speed = stats.get("pcie_max_link_speed")
            max_width = stats.get("pcie_max_link_width")
            max_link = " ".join(
                value for value in (
                    str(max_speed).strip() if max_speed else "",
                    f"x{max_width}" if max_width else "",
                ) if value
            )
            current_rate = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*GT/s", current_link, re.I)
            maximum_rate = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*GT/s", max_link, re.I)
            graph_value = None
            if current_rate:
                max_gt_s = float(maximum_rate.group(1)) if maximum_rate else float(current_rate.group(1))
                if max_gt_s > 0:
                    graph_value = min(float(current_rate.group(1)) / max_gt_s * 100, 100)
            add(
                "gpu_pcie",
                "PCIe Link",
                current_link,
                f"Maximum {max_link} · sampled each refresh" if max_link else "Sampled each refresh",
                "clock",
                graph_value,
            )

        return metrics

    @staticmethod
    def _get_summary_metric_readings(stats: dict) -> dict:
        sensor_metrics = GpuZView._get_gpu_sensor_metric_readings(stats)
        return dict(list(sensor_metrics.items())[:3])

    @staticmethod
    def _get_sensor_metric_readings(
        stats: dict,
        cpu_usage: str,
        cpu_temp: int | None,
        ram_usage: str,
        swap_usage: str,
        net_down_mbps: float,
        net_up_mbps: float,
        cpu_core_stats: dict | None = None,
        gateway_latency_ms: float | None = None,
    ) -> dict:
        metrics = GpuZView._get_gpu_sensor_metric_readings(stats)

        def percent_from_text(value):
            match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%", str(value or ""))
            return float(match.group(1)) if match else None

        cpu_percent = percent_from_text(cpu_usage)

        if cpu_temp is not None and cpu_temp > 0:
            metrics["cpu_temperature"] = {
                "title": "CPU Temperature",
                "value": f"{cpu_temp:g} °C",
                "detail": "",
                "gauge_type": "cpu_temp",
                "graph_value": min(float(cpu_temp) / 110 * 100, 100),
            }

        core_readings = []
        for core_index, core_stats in sorted((cpu_core_stats or {}).items()):
            core_usage = core_stats.get("usage")
            if core_usage is None or core_usage < 0:
                continue
            current_mhz = core_stats.get("current_mhz")
            max_mhz = core_stats.get("max_mhz")
            clock_detail = ""
            if current_mhz is not None:
                clock_detail = f"{current_mhz / 1000:.2f} GHz"
                if max_mhz is not None:
                    clock_detail += f" / {max_mhz / 1000:.2f} GHz max"
            core_readings.append({
                "index": core_index,
                "usage": core_usage,
                "clock": clock_detail,
            })
        if core_readings or cpu_percent is not None:
            core_count = (
                "1 core" if len(core_readings) == 1
                else f"{len(core_readings)} cores"
            )
            value_parts = []
            if cpu_percent is not None:
                value_parts.append(f"Overall {cpu_percent:g}%")
            if core_readings:
                value_parts.append(core_count)
            metrics["cpu_cores"] = {
                "title": "CPU Usage",
                "value": " · ".join(value_parts),
                "detail": (
                    "Colored lines show per-core history"
                    if core_readings else "Per-core readings unavailable"
                ),
                "gauge_type": "cpu_cores",
                "graph_value": None,
                "series": {
                    core["index"]: core["usage"] for core in core_readings
                },
                "cores": core_readings,
            }

        ram_percent = percent_from_text(ram_usage)
        if ram_percent is not None:
            ram_capacity = re.search(
                r"([0-9.]+\s*GB\s*/\s*[0-9.]+\s*GB)", str(ram_usage)
            )
            metrics["ram_usage"] = {
                "title": "RAM Usage",
                "value": f"{ram_percent:g} %",
                "detail": ram_capacity.group(1).replace(" ", "") if ram_capacity else "",
                "gauge_type": "ram",
                "graph_value": min(ram_percent, 100),
            }

        swap_percent = percent_from_text(swap_usage)
        if swap_percent is not None:
            swap_capacity = re.search(
                r"([0-9.]+\s*GB\s*/\s*[0-9.]+\s*GB)", str(swap_usage)
            )
            metrics["swap_usage"] = {
                "title": "Swap Usage",
                "value": f"{swap_percent:g} %",
                "detail": swap_capacity.group(1).replace(" ", "") if swap_capacity else "",
                "gauge_type": "swap",
                "graph_value": min(swap_percent, 100),
            }

        for key, title, speed, gauge_type in (
            ("net_down", "Network Download", net_down_mbps, "net_down"),
            ("net_up", "Network Upload", net_up_mbps, "net_up"),
        ):
            if speed is not None and speed >= 0:
                metrics[key] = {
                    "title": title,
                    "value": f"{speed:.1f} Mb/s",
                    "detail": "",
                    "gauge_type": gauge_type,
                    "graph_value": min(float(speed) / 1000 * 100, 100),
                }

        if gateway_latency_ms is not None and gateway_latency_ms >= 0:
            metrics["net_latency"] = {
                "title": "Gateway Latency",
                "value": f"{gateway_latency_ms:g} ms",
                "detail": "Default gateway",
                "gauge_type": "net_down",
                "graph_value": min(float(gateway_latency_ms) / 200 * 100, 100),
            }

        metric_order = (
            "usage", "temperature", "vram_used", "gpu_clock", "vram_clock",
            "hotspot", "memory_bus", "gtt_used", "power", "fan", "voltage",
            "gpu_encoder", "gpu_decoder", "gpu_video_engine", "gpu_pcie", "cpu_cores",
            "cpu_temperature", "ram_usage", "swap_usage",
            "net_down", "net_up", "net_latency",
        )
        metric_positions = {key: index for index, key in enumerate(metric_order)}

        return dict(sorted(
            metrics.items(),
            key=lambda item: metric_positions[item[0]],
        ))

    def _add_live_metric_card(
        self, flow, cards, key: str, metric: dict, card_class: str
    ):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.add_css_class(card_class)
        card.set_hexpand(True)

        title_label = Gtk.Label(label=metric["title"])
        title_label.set_xalign(0)
        title_label.add_css_class("gpuz-summary-health-title")
        value_label = Gtk.Label(label="—")
        value_label.set_xalign(0)
        value_label.add_css_class("gpuz-summary-health-value")
        detail_label = Gtk.Label(label="")
        detail_label.set_xalign(0)
        detail_label.add_css_class("gpuz-summary-health-detail")
        sparkline_height = 48 if key == "cpu_cores" else 28
        sparkline = SparklineWidget(
            width=220, height=sparkline_height, gauge_type=metric["gauge_type"]
        )
        sparkline.set_hexpand(True)
        sparkline.set_margin_top(2)
        sparkline.set_visible(False)

        card.append(title_label)
        card.append(value_label)
        card.append(detail_label)
        card.append(sparkline)
        core_flow = None
        if key == "cpu_cores":
            core_flow = Gtk.FlowBox()
            core_flow.set_selection_mode(Gtk.SelectionMode.NONE)
            core_flow.set_homogeneous(True)
            core_flow.set_min_children_per_line(2)
            core_flow.set_max_children_per_line(4)
            core_flow.set_row_spacing(4)
            core_flow.set_column_spacing(8)
            card.append(core_flow)

        metric_order = (
            "usage", "temperature", "vram_used", "gpu_clock", "vram_clock",
            "hotspot", "memory_bus", "gtt_used", "power", "fan", "voltage",
            "gpu_encoder", "gpu_decoder", "gpu_video_engine", "gpu_pcie", "cpu_cores",
            "cpu_temperature", "ram_usage", "swap_usage",
            "net_down", "net_up", "net_latency",
        )

        position = sum(
            1
            for existing_key in cards
            if metric_order.index(existing_key) < metric_order.index(key)
        )
        flow.insert(card, position)
        tooltip_state = {"text": ""}
        if card_class == "gpuz-sensor-metric-card":
            def query_tooltip(_widget, _x, _y, _keyboard_tooltip, tooltip):
                if not tooltip_state["text"]:
                    return False
                tooltip.set_text(tooltip_state["text"])
                return True

            card.set_has_tooltip(True)
            card.connect("query-tooltip", query_tooltip)
            flow_child = card.get_parent()
            if flow_child is not None:
                flow_child.set_has_tooltip(True)
                flow_child.connect("query-tooltip", query_tooltip)

        cards[key] = {
            "widget": card,
            "title": title_label,
            "value": value_label,
            "detail": detail_label,
            "sparkline": sparkline,
            "core_flow": core_flow,
            "core_labels": {},
            "tooltip_state": tooltip_state,
        }

    @staticmethod
    def _sensor_metric_tooltip(key: str, metric: dict) -> str:
        descriptions = {
            "usage": "GPU workload currently in use.",
            "gpu_encoder": "Current GPU video encoder utilization.",
            "gpu_decoder": "Current GPU video decoder utilization.",
            "gpu_video_engine": "Current combined GPU video encode/decode engine utilization.",
            "gpu_pcie": "Current PCIe link speed and width, sampled each refresh.",
            "temperature": "Current GPU core temperature.",
            "vram_used": "Dedicated video memory currently in use.",
            "gpu_clock": "Current GPU core clock frequency.",
            "vram_clock": "Current video memory clock frequency.",
            "hotspot": "Peak reported GPU die temperature.",
            "memory_bus": "Utilization of the GPU memory controller.",
            "gtt_used": "System memory currently allocated to the GPU.",
            "power": "Current GPU power draw.",
            "fan": "Reported GPU fan speed.",
            "voltage": "Current GPU core voltage.",
            "cpu_usage": "Current processor utilization.",
            "cpu_cores": "Current utilization and clock speed for each CPU core.",
            "cpu_temperature": "Current CPU temperature.",
            "ram_usage": "System memory currently in use.",
            "swap_usage": "Swap space currently in use.",
            "net_down": "Current network download rate.",
            "net_up": "Current network upload rate.",
            "net_latency": "Round-trip latency to the default network gateway.",
        }
        reading = metric["value"]
        if metric["detail"]:
            reading = f"{reading} ({metric['detail']})"
        description = descriptions.get(key, f"{metric['title']} live reading.")
        return f"{description}\nCurrent reading: {reading}"

    def _update_live_metric_cards(
        self, flow, cards, empty_label, metrics: dict,
        card_class="gpuz-summary-health-card",
    ):
        for key, metric in metrics.items():
            if key not in cards:
                self._add_live_metric_card(flow, cards, key, metric, card_class)

            card = cards[key]
            card["widget"].set_visible(True)
            if key == "cpu_cores":
                card["value"].set_label(metric["value"])
                card["detail"].set_label(metric["detail"])
                core_ids = {core["index"] for core in metric["cores"]}
                if core_ids != set(card["core_labels"]):
                    child = card["core_flow"].get_first_child()
                    while child is not None:
                        next_child = child.get_next_sibling()
                        card["core_flow"].remove(child)
                        child = next_child
                    card["core_labels"].clear()
                    for core in metric["cores"]:
                        label = Gtk.Label()
                        label.set_xalign(0)
                        label.set_hexpand(True)
                        card["core_flow"].append(label)
                        card["core_labels"][core["index"]] = label
                for core in metric["cores"]:
                    color = SparklineWidget.series_color(core["index"])
                    label = card["core_labels"][core["index"]]
                    clock = f" · {core['clock']}" if core["clock"] else ""
                    label.set_markup(
                        f'<span foreground="{color}">●</span> '
                        f'Core {core["index"]}: {core["usage"]:g}%{clock}'
                    )
                card["core_flow"].set_visible(bool(metric["cores"]))
            if card_class == "gpuz-sensor-metric-card":
                card["tooltip_state"]["text"] = self._sensor_metric_tooltip(
                    key, metric
                )
            self._set_live_label(card, "value", metric["value"])
            self._set_live_label(card, "detail", metric["detail"])
            if key == "cpu_cores":
                has_core_series = bool(metric["series"])
                card["sparkline"].set_visible(has_core_series)
                if has_core_series:
                    card["sparkline"].push_series_values(metric["series"])
            else:
                graph_value = metric["graph_value"]
                card["sparkline"].set_visible(graph_value is not None)
                if graph_value is not None:
                    card["sparkline"].push_value(graph_value)

        for key, card in cards.items():
            if key not in metrics:
                card["widget"].set_visible(False)

        if empty_label is not None:
            empty_label.set_visible(not metrics)

    def _update_summary_health_metrics(self, stats: dict):
        if not hasattr(self, "_summary_health_flow"):
            return

        metrics = self._get_summary_metric_readings(stats)
        self._update_live_metric_cards(
            self._summary_health_flow,
            self._summary_metric_cards,
            self._summary_health_empty_label,
            metrics,
        )

    def _reset_summary_metric_cards(self):
        if not hasattr(self, "_summary_health_flow"):
            return
        child = self._summary_health_flow.get_first_child()
        while child is not None:
            next_child = child.get_next_sibling()
            self._summary_health_flow.remove(child)
            child = next_child
        self._summary_metric_cards.clear()
        self._summary_health_empty_label.set_visible(True)

    def _reset_sensor_metric_cards(self):
        if not hasattr(self, "_sensor_metric_sections"):
            return
        for section in self._sensor_metric_sections.values():
            flow = section["flow"]
            child = flow.get_first_child()
            while child is not None:
                next_child = child.get_next_sibling()
                flow.remove(child)
                child = next_child
            section["cards"].clear()
            section["empty_label"].set_visible(True)

    def update_summary_data(self, data: dict):
        """Update GPU list and refresh UI when fresh summary data arrives."""
        selected_gpu = self._get_current_gpu()
        self.summary_data = data

        self.gpus = _prioritize_display_gpus(
            self._extract_gpu_list(),
            _get_enabled_display_gpu_indices(),
        )
        selected_idx = _find_gpu_index(self.gpus, selected_gpu)
        if selected_idx is not None:
            self.selected_gpu_idx = selected_idx
        elif self.selected_gpu_idx >= len(self.gpus):
            self.selected_gpu_idx = 0

        gpu_labels = [self._get_gpu_display_name(g) for g in self.gpus]
        if not gpu_labels:
            gpu_labels = ["Default Graphics"]

        if hasattr(self, "gpu_dropdown"):
            str_list = Gtk.StringList.new(gpu_labels)
            self._updating_gpu_order = True
            self.gpu_dropdown.set_model(str_list)
            self.gpu_dropdown.set_selected(self.selected_gpu_idx)
            self._updating_gpu_order = False
            self._update_gpu_selector_logo()

        self._reset_summary_metric_cards()
        self._reset_sensor_metric_cards()
        if self.sensor_only:
            self._update_sensors()
            return
        if hasattr(self, "card_content_box"):
            self._refresh_graphics_card_content()
        if hasattr(self, "_system_overview_flow"):
            self._refresh_system_overview_cards()
        self._update_sensors()

    def _on_gpu_selected(self, dropdown, _pspec):
        if self._updating_gpu_order:
            return
        idx = dropdown.get_selected()
        if 0 <= idx < len(self.gpus):
            self.selected_gpu_idx = idx
            self._update_gpu_selector_logo()
            self._reset_summary_metric_cards()
            self._reset_sensor_metric_cards()
            if not self.sensor_only:
                self._refresh_graphics_card_content()
            self._update_sensors()
            self._sync_gpu_selection(idx)
            self._scroll_gpu_pages_to_top()

    def _sync_gpu_selection(self, selected_idx: int):
        selected_gpu = (
            self.gpus[selected_idx]
            if 0 <= selected_idx < len(getattr(self, "gpus", []))
            else {}
        )
        for view_name in ("summary_gpuz_view", "sensor_info_view"):
            other_view = getattr(self.app, view_name, None)
            if other_view is None or other_view is self:
                continue
            other_gpus = getattr(other_view, "gpus", [])
            other_idx = _find_gpu_index(other_gpus, selected_gpu)
            if other_idx is None and selected_idx < len(other_gpus):
                other_idx = selected_idx
            if (
                other_idx is None
                or getattr(other_view, "selected_gpu_idx", 0) == other_idx
            ):
                continue
            dropdown = getattr(other_view, "gpu_dropdown", None)
            if dropdown is not None:
                dropdown.set_selected(other_idx)

    def _scroll_gpu_pages_to_top(self):
        """Reset GPU-Z page positions when switching GPUs."""
        for scroll_name in ("card_scroll", "sensors_scroll"):
            scroll = getattr(self, scroll_name, None)
            if scroll is not None:
                scroll.get_vadjustment().set_value(0)

    def _update_gpu_selector_logo(self):
        gpu = self._get_current_gpu()
        gpu_name = self._get_gpu_display_name(gpu)
        from OpenGLViewer import get_gpuz_vendor_logo_pixbuf
        from Common import getGpuImage

        pixbuf = get_gpuz_vendor_logo_pixbuf(gpu_name) or getGpuImage(gpu_name)
        self.gpu_selector_logo.set_from_pixbuf(pixbuf)

    # -----------------------------------------------------------------------
    # Sensor Polling Loop
    # -----------------------------------------------------------------------

    def _start_sensor_polling(self):
        if self.sensor_timer_id:
            GLib.source_remove(self.sensor_timer_id)
            self.sensor_timer_id = 0

        def _poll():
            if not self.get_mapped():
                return True
            if not self.embedded and getattr(self.app, "current_view_mode", "gpuz") != "gpuz":
                return True
            now = time.monotonic()
            if now - getattr(self, "_last_display_gpu_check", 0.0) >= 5:
                self._last_display_gpu_check = now
                self._refresh_active_display_gpu_order()
            self._update_sensors()
            return True

        interval = getattr(self.app, "_current_refresh_interval_ms", 1000)
        self.sensor_timer_id = GLib.timeout_add(interval, _poll)

    def _refresh_active_display_gpu_order(self):
        active_indices = _get_enabled_display_gpu_indices()
        if not active_indices:
            return
        ordered_gpus = _prioritize_display_gpus(self.gpus, active_indices)
        if [g.get("card_name") for g in ordered_gpus] == [
            g.get("card_name") for g in self.gpus
        ]:
            return

        selected_gpu = self._get_current_gpu()
        self.gpus = ordered_gpus
        selected_idx = _find_gpu_index(self.gpus, selected_gpu)
        if selected_idx is not None:
            self.selected_gpu_idx = selected_idx

        if hasattr(self, "gpu_dropdown"):
            labels = [self._get_gpu_display_name(g) for g in self.gpus]
            self._updating_gpu_order = True
            self.gpu_dropdown.set_model(Gtk.StringList.new(labels))
            self.gpu_dropdown.set_selected(self.selected_gpu_idx)
            self._updating_gpu_order = False
            self._update_gpu_selector_logo()
            self._reset_summary_metric_cards()
            self._reset_sensor_metric_cards()
            if not self.sensor_only and hasattr(self, "card_content_box"):
                self._refresh_graphics_card_content()
            self._update_sensors()
            self._sync_gpu_selection(self.selected_gpu_idx)

    def set_refresh_interval(self, interval_ms: int):
        self.app._current_refresh_interval_ms = interval_ms
        if self.sensor_timer_id:
            self._start_sensor_polling()

    def _on_destroy(self, _widget):
        if self.sensor_timer_id:
            GLib.source_remove(self.sensor_timer_id)
            self.sensor_timer_id = 0
        display = Gdk.Display.get_default()
        if hasattr(self, '_css_provider') and self._css_provider and display:
            try:
                Gtk.StyleContext.remove_provider_for_display(display, self._css_provider)
            except Exception:
                pass
            self._css_provider = None
