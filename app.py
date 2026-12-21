# -*- coding: utf-8 -*-
# T2 중앙 게이트 공유 버전 — 2026-09-11
import html
import json
import streamlit as st
import pandas as pd
import numpy as np
import gspread
from google.oauth2.service_account import Credentials
import re
import threading
import xml.etree.ElementTree as ET
from urllib.parse import unquote
import requests
import time
from datetime import datetime, timedelta, timezone
st.set_page_config(page_title="T2 보안검색 환승부 잡지", layout="wide", initial_sidebar_state="collapsed")
# Fork와 GitHub 아이콘이 있는 도구 모음만 숨깁니다.
# 사이드바 화살표와 점 세 개 메뉴는 유지합니다.
st.markdown(
    """
    <style>
    [data-testid="stToolbarActions"] {
        display: none !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# KST 시간 세팅
KST = timezone(timedelta(hours=9))
now_kst_time = datetime.now(KST)
# 크리스마스 기간(12/19~12/25, 한국시간)에만 동편 표는 선물 썰매, 서편 표는 산타모자 비행기를 보여 줍니다. 26일 0시부터 저절로 원래 비행기로 돌아갑니다.
XMAS_MODE = (now_kst_time.month == 12 and 19 <= now_kst_time.day <= 25)
XMAS_SLEIGH = ('<path d="M1.6,19 H19.4 Q22.6,19 22.6,15.6" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"/>'
               '<path d="M6,13 V19 M16.5,13 V19" stroke="currentColor" stroke-width="1.6"/>'
               '<path d="M2,6.2 Q2,5.2 3,5.2 H4.2 L4.8,9 H16.6 Q19.2,9 20.2,6.2 H22.4 Q22.4,10.4 19.6,13.6 H5.2 Q2,13.6 2,10.4 Z"/>'
               '<rect x="6.2" y="2.2" width="7.6" height="6.8" fill="#DC2626" stroke="#7F1D1D" stroke-width="0.6"/>'
               '<rect x="9.4" y="2.2" width="1.3" height="6.8" fill="#16A34A"/>'
               '<path d="M10,2.2 C7.6,-0.6 5.8,1.4 10,2.2 C14.2,1.4 12.4,-0.6 10,2.2" stroke="#16A34A" stroke-width="1.1" fill="none"/>')
XMAS_PLANE_HAT = ('<path d="M22,12 c0,1.1 -0.9,2 -2,2 H15 l-4,5 h-2 l2.5,-5 H6 l-2.5,2.5 H2 l1.5,-3.5 C3.2,12.7 3.2,11.3 3.5,11 L2,7.5 h1.5 l2.5,2.5 h5.5 l-2.5,-5 h2 l4,5 h5 c1.1,0 2,0.9 2,2 z" />'
                  '<path d="M14.2,10.4 L15.8,1.4 Q18,0.4 23.2,10.4 Z" fill="#DC2626" stroke="#7F1D1D" stroke-width="0.6"/>'
                  '<rect x="13.4" y="8.6" width="10.4" height="3.2" rx="1.6" fill="#FFFFFF" stroke="#333333" stroke-width="0.9"/>'
                  '<circle cx="14.9" cy="2.4" r="2.3" fill="#FFFFFF" stroke="#333333" stroke-width="0.9"/>')
def xmas_plane_svg(width, height, extra_style="", kind="sleigh"):
    body = XMAS_SLEIGH if kind == "sleigh" else XMAS_PLANE_HAT
    return (f'<svg viewBox="0 -1.5 24 25.5" width="{width}" height="{height}" fill="currentColor"{extra_style}>'
            f'{body}</svg>')
# 크리스마스 기간에만 화면에 옅은 눈이 내립니다(클릭·스크롤 방해 없음, PDF·사진 저장에는 안 찍힘).
XMAS_SNOW_HTML = '<style>.xmas-snow{position:fixed;inset:0;pointer-events:none;z-index:999;overflow:hidden}.xmas-snow span{position:absolute;top:-16px;display:block;line-height:0;animation-name:xmas-snow-fall;animation-timing-function:linear;animation-iteration-count:infinite}.xmas-snow svg{display:block;width:100%;height:100%}@keyframes xmas-snow-fall{from{transform:translate3d(0,-2vh,0) rotate(0deg)}to{transform:translate3d(var(--dx),104vh,0) rotate(var(--rot))}}.xmas-snow span:nth-child(1){left:1.3%;width:13px;height:13px;opacity:0.6;animation-duration:17.0s;animation-delay:-13.3s;--dx:10px;--rot:-180deg}.xmas-snow span:nth-child(2){left:5.3%;width:12px;height:12px;opacity:0.7;animation-duration:15.4s;animation-delay:-12.2s;--dx:-30px;--rot:-270deg}.xmas-snow span:nth-child(3){left:6.3%;width:13px;height:13px;opacity:0.7;animation-duration:16.7s;animation-delay:-11.6s;--dx:-30px;--rot:-270deg}.xmas-snow span:nth-child(4){left:10.8%;width:13px;height:13px;opacity:0.6;animation-duration:15.6s;animation-delay:-9.7s;--dx:20px;--rot:180deg}.xmas-snow span:nth-child(5){left:11.8%;width:10px;height:10px;opacity:0.8;animation-duration:15.2s;animation-delay:-11.8s;--dx:-10px;--rot:-270deg}.xmas-snow span:nth-child(6){left:17.2%;width:13px;height:13px;opacity:0.7;animation-duration:12.6s;animation-delay:-3.7s;--dx:-30px;--rot:180deg}.xmas-snow span:nth-child(7){left:19.6%;width:12px;height:12px;opacity:0.7;animation-duration:18.0s;animation-delay:-17.9s;--dx:-30px;--rot:270deg}.xmas-snow span:nth-child(8){left:22.8%;width:13px;height:13px;opacity:0.6;animation-duration:13.0s;animation-delay:-0.9s;--dx:-30px;--rot:-270deg}.xmas-snow span:nth-child(9){left:26.0%;width:12px;height:12px;opacity:0.6;animation-duration:11.5s;animation-delay:-0.2s;--dx:30px;--rot:180deg}.xmas-snow span:nth-child(10){left:27.1%;width:9px;height:9px;opacity:0.6;animation-duration:14.3s;animation-delay:-14.0s;--dx:10px;--rot:-270deg}.xmas-snow span:nth-child(11){left:31.1%;width:10px;height:10px;opacity:0.7;animation-duration:16.4s;animation-delay:-4.4s;--dx:-30px;--rot:270deg}.xmas-snow span:nth-child(12){left:32.4%;width:12px;height:12px;opacity:0.6;animation-duration:16.3s;animation-delay:-1.9s;--dx:-20px;--rot:180deg}.xmas-snow span:nth-child(13){left:35.4%;width:12px;height:12px;opacity:0.8;animation-duration:12.2s;animation-delay:-6.8s;--dx:10px;--rot:-180deg}.xmas-snow span:nth-child(14){left:40.5%;width:12px;height:12px;opacity:0.6;animation-duration:15.5s;animation-delay:-1.8s;--dx:10px;--rot:-180deg}.xmas-snow span:nth-child(15){left:42.0%;width:13px;height:13px;opacity:0.7;animation-duration:13.1s;animation-delay:-11.6s;--dx:-20px;--rot:-180deg}.xmas-snow span:nth-child(16){left:47.1%;width:13px;height:13px;opacity:0.7;animation-duration:15.5s;animation-delay:-1.6s;--dx:-20px;--rot:-180deg}.xmas-snow span:nth-child(17){left:47.8%;width:13px;height:13px;opacity:0.6;animation-duration:13.3s;animation-delay:-3.9s;--dx:-30px;--rot:180deg}.xmas-snow span:nth-child(18){left:50.6%;width:10px;height:10px;opacity:0.6;animation-duration:11.1s;animation-delay:-4.1s;--dx:20px;--rot:-270deg}.xmas-snow span:nth-child(19){left:55.8%;width:12px;height:12px;opacity:0.8;animation-duration:16.8s;animation-delay:-2.3s;--dx:10px;--rot:-180deg}.xmas-snow span:nth-child(20){left:56.3%;width:10px;height:10px;opacity:0.8;animation-duration:16.7s;animation-delay:-4.2s;--dx:-20px;--rot:-180deg}.xmas-snow span:nth-child(21){left:60.7%;width:13px;height:13px;opacity:0.7;animation-duration:12.4s;animation-delay:-11.8s;--dx:10px;--rot:180deg}.xmas-snow span:nth-child(22){left:61.9%;width:9px;height:9px;opacity:0.7;animation-duration:11.3s;animation-delay:-10.9s;--dx:-20px;--rot:-270deg}.xmas-snow span:nth-child(23){left:65.9%;width:13px;height:13px;opacity:0.6;animation-duration:14.4s;animation-delay:-7.5s;--dx:30px;--rot:180deg}.xmas-snow span:nth-child(24){left:68.3%;width:13px;height:13px;opacity:0.6;animation-duration:15.6s;animation-delay:-9.6s;--dx:-30px;--rot:270deg}.xmas-snow span:nth-child(25){left:73.3%;width:10px;height:10px;opacity:0.6;animation-duration:16.2s;animation-delay:-1.1s;--dx:10px;--rot:-270deg}.xmas-snow span:nth-child(26){left:73.7%;width:10px;height:10px;opacity:0.7;animation-duration:13.0s;animation-delay:-6.9s;--dx:-20px;--rot:180deg}.xmas-snow span:nth-child(27){left:76.9%;width:12px;height:12px;opacity:0.8;animation-duration:17.9s;animation-delay:-11.8s;--dx:30px;--rot:-180deg}.xmas-snow span:nth-child(28){left:79.5%;width:9px;height:9px;opacity:0.6;animation-duration:14.3s;animation-delay:-5.1s;--dx:-10px;--rot:180deg}.xmas-snow span:nth-child(29){left:84.1%;width:9px;height:9px;opacity:0.6;animation-duration:14.4s;animation-delay:-10.5s;--dx:-10px;--rot:-180deg}.xmas-snow span:nth-child(30){left:85.5%;width:13px;height:13px;opacity:0.7;animation-duration:13.6s;animation-delay:-0.6s;--dx:30px;--rot:-180deg}.xmas-snow span:nth-child(31){left:89.3%;width:12px;height:12px;opacity:0.7;animation-duration:17.3s;animation-delay:-15.1s;--dx:10px;--rot:180deg}.xmas-snow span:nth-child(32){left:92.9%;width:13px;height:13px;opacity:0.6;animation-duration:15.6s;animation-delay:-5.9s;--dx:-30px;--rot:180deg}.xmas-snow span:nth-child(33){left:94.4%;width:9px;height:9px;opacity:0.7;animation-duration:18.0s;animation-delay:-15.8s;--dx:30px;--rot:270deg}.xmas-snow span:nth-child(34){left:99.8%;width:13px;height:13px;opacity:0.8;animation-duration:14.2s;animation-delay:-6.6s;--dx:20px;--rot:180deg}@media print{.xmas-snow{display:none !important}}@media (prefers-reduced-motion: reduce){.xmas-snow{display:none}}</style><div class="xmas-snow" aria-hidden="true"><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span><span><svg viewBox="0 0 16 16" fill="none" stroke="#8DB9E2" stroke-width="1.5" stroke-linecap="round"><path d="M8 1v14M2 4.5l12 7M2 11.5l12-7M6 2.5l2 1.5 2-1.5M6 13.5l2-1.5 2 1.5"/></svg></span></div>'
def xmas_pair_svg(width, height):
    # 위쪽 안내칸용: 썰매(동편)와 산타모자 비행기(서편)를 한 그림에 나란히
    return (f'<svg viewBox="0 -1.5 50 25.5" width="{width}" height="{height}" fill="currentColor">'
            f'<g>{XMAS_SLEIGH}</g><g transform="translate(26,0)">{XMAS_PLANE_HAT}</g></svg>')
today_date_str = now_kst_time.strftime("%Y-%m-%d")
tomorrow_date_str = (now_kst_time + timedelta(days=1)).strftime("%Y-%m-%d")
# 새벽 1시 강제 초기화는 사용하지 않습니다.
SHEET_NAME = "보안검색_데이터_공유"
# 각 화면은 아래의 공유 상태 확인기로 갱신됩니다.
@st.cache_resource(show_spinner=False)
def get_gspread_client():
    creds_dict = dict(st.secrets["gcp"])
    scopes = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    return gspread.authorize(creds)
@st.cache_resource(show_spinner=False)
def get_spreadsheet():
    client = get_gspread_client()
    return client.open(SHEET_NAME)
def pad_rows(rows):
    """빈 칸이 생략된 줄을 가장 긴 줄 길이에 맞춰 ''로 채웁니다(get_all_values와 같은 모양)."""
    rows = [list(r) for r in (rows or [])]
    width = max((len(r) for r in rows), default=0)
    return [r + [''] * (width - len(r)) for r in rows]
@st.cache_data(ttl=300, max_entries=1, show_spinner=False)
def load_sheet_values():
    """승객수(pax_data)·파일목록(file_list) 두 시트를 구글 요청 1번으로 함께 읽습니다(5분 보관).
    한 번에 읽기가 실패하면 시트별로 따로 읽습니다."""
    try:
        spreadsheet = get_spreadsheet()
    except Exception:
        return {"pax_data": [], "file_list": []}
    try:
        result = spreadsheet.values_batch_get(["'pax_data'", "'file_list'"])
        ranges = result.get("valueRanges", [])
        if len(ranges) == 2:
            return {"pax_data": pad_rows(ranges[0].get("values", [])),
                    "file_list": pad_rows(ranges[1].get("values", []))}
    except Exception:
        pass
    values = {}
    for name in ("pax_data", "file_list"):
        try:
            values[name] = spreadsheet.worksheet(name).get_all_values()
        except Exception:
            values[name] = []
    return values
def load_file_list():
    try:
        data = load_sheet_values()["file_list"]
        if len(data) > 1:
            df = pd.DataFrame(data[1:], columns=data[0])
            if '조회일자' not in df.columns: df['조회일자'] = today_date_str
            return df
    except: pass
    return pd.DataFrame()
def load_pax_data():
    try:
        data = load_sheet_values()["pax_data"]
        if len(data) > 1:
            df = pd.DataFrame(data[1:], columns=data[0])
            if '조회일자' not in df.columns: df['조회일자'] = today_date_str
            
            rename_map = {}
            for col in df.columns:
                c_upper = str(col).strip().upper()
                if c_upper in ['FLT', '편명', 'FLIGHT']: rename_map[col] = '편명'
                elif c_upper in ['ROUTE', '출발지', 'DEST']: rename_map[col] = '출발지'
                elif c_upper in ['ICN/O BKG', 'BKG', '승객수', 'PAX', 'T/S']: 
                    if '승객수' not in df.columns and '승객수' not in rename_map.values():
                        rename_map[col] = '승객수'
            if rename_map:
                df = df.rename(columns=rename_map)
            return df
    except: pass
    return pd.DataFrame()
# 서버 전체가 함께 사용하는 게이트 수집기입니다.
# 이 작업 스레드에서는 st.* 함수를 호출하지 않습니다.
GATE_REFRESH_SECONDS = 120
SCREEN_CHECK_SECONDS = 2
GATE_ENGINE_VERSION = "central-gates-2026-12-07-v9-timeout8-carryover"
GATE_COLUMNS = ["편명", "시간", "게이트", "출발지", "출구", "운항상태", "공항명"]
# 결항·회항 편은 게이트 칸에 상태를 표시하고 합계에서 제외합니다.
def cancel_status(value):
    text = str(value or "").strip().upper()
    if "결항" in text or "CANCEL" in text: return "결항"
    if "회항" in text or "DIVERT" in text: return "회항"
    return ""
# 공항이 보내는 실제 상태로 비행기 표시를 정합니다. 상태가 없으면 기존 시간 기준을 씁니다.
def arrival_phase(value):
    text = str(value or "").strip().upper()
    if "착륙" in text or "LANDED" in text: return "landing"
    if "도착" in text or "ARRIVED" in text: return "landed"
    return ""
# 공항 API의 한글 공항명입니다. 한글이 없으면 쓰지 않고, 끝에 붙은 코드는 뗍니다.
def korean_airport_name(value):
    text = re.sub(r"\s*\([A-Za-z]{3}\)\s*$", "", str(value or "").strip())
    return text if re.search(r"[가-힣]", text) else ""
# 목록(IATA_CITY_MAP)에 없어 코드만 남은 출발지에 공항 API의 한글 공항명을 붙입니다.
def add_airport_name(route, code, name):
    route = str(route)
    if (isinstance(name, str) and name and re.fullmatch(r"[A-Z]{3}", route)
            and str(code).strip().upper() == route):
        return f"{name}({route})"
    return route
# 실제 공항 API 항목 이름을 API별로 한 번만 로그에 남깁니다(확인용, 화면에는 표시 안 함).
LOGGED_API_FIELDS = set()
def log_api_fields_once(source, fields, rows):
    try:
        if source in LOGGED_API_FIELDS:
            return
        LOGGED_API_FIELDS.add(source)
        unknown = sorted({f"{row['출발지']}={row['공항명'] or '-'}" for row in rows
                          if row["출발지"] and row["출발지"] not in IATA_CITY_MAP})
        print(f"[공항 API 항목] {source or '응답'}: {', '.join(sorted(fields))}"
              f" · 예: airport={fields.get('airport', '')!r}, airportcode={fields.get('airportcode', '')!r}"
              f" · 목록에 없는 코드 {len(unknown)}개: {', '.join(unknown[:10]) or '없음'}", flush=True)
    except Exception:
        pass
# 공항 API가 편명 끝에 알파벳(Y·D 등)을 보내는지 확인용으로 로그에만 남깁니다(화면에는 표시 안 함).
LOGGED_LETTER_FLIGHTS = set()
def log_letter_flights(source, search_date, found):
    try:
        key = (source, search_date, tuple(found))
        if key in LOGGED_LETTER_FLIGHTS:
            return
        LOGGED_LETTER_FLIGHTS.add(key)
        print(f"[공항 API 알파벳 편명] {source or '응답'} 조회일 {search_date or '-'}: "
              f"{', '.join(found[:15]) or '없음'}", flush=True)
    except Exception:
        pass
class GateFetchError(Exception):
    """화면에 표시할 수 있는 비밀키 없는 오류입니다."""
def parse_gate_xml(xml_text, source="", search_date=""):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        raise GateFetchError("공항에서 받은 응답 형식을 읽지 못했습니다.") from None
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1].lower()
    code = (root.findtext(".//resultcode") or "").strip()
    message = (root.findtext(".//resultmsg") or "").strip().upper()
    if code:
        success = code in {"0", "00", "000", "0000"}
    else:
        success = "NORMAL SERVICE" in message or message in {"OK", "SUCCESS", "정상"}
    if not success:
        safe_code = code if re.fullmatch(r"[A-Za-z0-9_-]{1,32}", code) else "확인 불가"
        raise GateFetchError(f"공항 응답 코드: {safe_code}")
    rows = []
    sample_fields = None
    letter_flights = []
    for item in root.findall(".//item"):
        fields = {child.tag: (child.text or "").strip() for child in item}
        def pick(*names):
            return next((fields[name.lower()] for name in names if fields.get(name.lower())), "")
        raw_flight = pick("flightId", "fid").upper().replace("DAL", "DL").replace("KAL", "KE").replace("AAR", "OZ")
        flight = clean_flight_no(raw_flight)
        # 지연편은 공항이 붙여 보낸 끝 알파벳(Y·D 등)을 그대로 둡니다. 예정일이 조회일보다 앞선 편은 Y를 붙입니다.
        schedule = pick("scheduleDateTime")
        if (re.search(r"\d[A-Z]$", raw_flight.replace(" ", ""))
                or (search_date and re.fullmatch(r"\d{12}|\d{14}", schedule) and schedule[:8] < search_date)):
            letter_flights.append(f"{raw_flight}(예정 {schedule or '-'}·변경 {pick('estimatedDateTime') or '-'})")
        letter = re.fullmatch(r"[A-Z]+\d+([A-Z])", raw_flight.replace(" ", ""))
        if letter:
            flight += letter.group(1)
        elif search_date and re.fullmatch(r"\d{12}|\d{14}", schedule) and schedule[:8] < search_date:
            flight += "Y"
        if not re.fullmatch(r"(?:KE|OZ|DL)\d+[A-Z]?", flight):
            continue
        formatted_time = ""
        for name in ("estimatedDateTime", "scheduleDateTime"):
            value = pick(name)
            if re.fullmatch(r"\d{12}", value):
                value = value[-4:]
            elif re.fullmatch(r"\d{14}", value):
                value = value[-6:-2]
            match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", value)
            if match:
                hour, minute = map(int, match.groups())
            elif re.fullmatch(r"\d{3,4}", value):
                value = value.zfill(4)
                hour, minute = int(value[:2]), int(value[2:])
            else:
                continue
            if 0 <= hour <= 23 and 0 <= minute <= 59:
                formatted_time = f"{hour:02d}:{minute:02d}"
                break
        rows.append({"편명": flight, "시간": formatted_time,
                     "게이트": pick("gateNumber", "fstandPosition"),
                     "출발지": pick("airportCode", "airport"),
                     "출구": pick("exitNumber"),
                     "운항상태": pick("remark", "rmkKor", "rmkEng"),
                     "공항명": korean_airport_name(pick("airport"))})
        if sample_fields is None:
            sample_fields = fields
    if rows:
        log_api_fields_once(source, sample_fields, rows)
    log_letter_flights(source, search_date, letter_flights)
    # 행 구성은 기존과 같게 유지합니다(운항상태 때문에 같은 편이 늘어나지 않게).
    return (pd.DataFrame(rows, columns=GATE_COLUMNS)
            .drop_duplicates(subset=["편명", "시간", "게이트", "출발지", "출구"])
            .reset_index(drop=True))
def valid_gate_numbers(data):
    numbers = pd.to_numeric(data["게이트"], errors="coerce")
    return numbers.where((numbers > 0) & (numbers < float("inf")) & (numbers % 1 == 0))
def supplement_missing_gates(primary, secondary):
    """같은 조회일·편명의 누락 게이트만 보충하며 1차의 유효한 게이트는 유지합니다."""
    result = primary.copy(deep=True)
    missing = valid_gate_numbers(result).isna()
    candidates = secondary[["편명", "게이트"]].copy()
    candidates["게이트"] = valid_gate_numbers(candidates)
    candidates = candidates.dropna(subset=["게이트"]).drop_duplicates()
    # 동일 편명에 서로 다른 게이트가 있으면 임의로 하나를 고르지 않습니다.
    candidates = candidates[~candidates["편명"].duplicated(keep=False)]
    lookup = candidates.set_index("편명")["게이트"]
    replacement = result["편명"].map(lookup)
    fill = missing & replacement.notna()
    result.loc[fill, "게이트"] = replacement.loc[fill].astype(int).astype(str)
    return result, int(fill.sum())
def fetch_gate_payload(api_key, search_date_str):
    """조회 한 회차. 1차 실패·빈 목록·누락 게이트가 있을 때 2차를 확인합니다."""
    common = {"serviceKey": api_key, "type": "xml", "numOfRows": 1800, "pageNo": 1}
    endpoints = [
        ("1차 API", "https://apis.data.go.kr/B551177/StatusOfPassengerFlightsDeOdp/getPassengerArrivalsDeOdp",
         {"searchday": search_date_str, "from_time": "0000", "to_time": "2400"}),
        ("2차 API", "https://apis.data.go.kr/B551177/statusOfAllFltDeOdp/getFltArrivalsDeOdp",
         {"searchdtCode": "S", "searchDate": search_date_str, "searchFrom": "0000", "searchTo": "2359", "passengerOrCargo": "P"}),
    ]
    errors = []
    # 로그 전용 상세 사유(오류 종류 포함). 화면 문구는 errors 그대로 사용합니다.
    details = []
    primary_payload = None
    for source, url, params in endpoints:
        for attempt in range(2):
            response = None
            retryable = True
            try:
                response = requests.get(url, params={**common, **params},
                    headers={"User-Agent": "Mozilla/5.0", "Accept": "application/xml"}, timeout=(5, 8))
                if response.status_code != 200:
                    retryable = response.status_code == 429 or response.status_code >= 500
                    raise GateFetchError(f"HTTP {response.status_code}")
                data = parse_gate_xml(response.text, source, search_date_str)
                if not data.empty:
                    received_at = datetime.now(KST)
                    if source == "1차 API":
                        primary_payload = {"data": data, "fetched_at": received_at, "source": source}
                        if valid_gate_numbers(data).notna().all():
                            return primary_payload
                        # 항공편마다 요청하지 않고 2차 전체 목록을 한 회차만 조회합니다.
                        break
                    if primary_payload is not None:
                        combined, filled_count = supplement_missing_gates(primary_payload["data"], data)
                        if filled_count:
                            return {"data": combined, "fetched_at": primary_payload["fetched_at"],
                                    "source": f"1차 API + 2차 게이트 보충 {filled_count}건"}
                        return primary_payload
                    if details:
                        # 1차가 실패했지만 2차로 정상 수신한 경우를 로그에만 남깁니다.
                        try:
                            print(f"[게이트 2차 대체] {received_at:%Y-%m-%d %H:%M:%S} 조회일 {search_date_str} · "
                                  f"{' / '.join(details)} → {source}로 정상 수신", flush=True)
                        except Exception:
                            pass
                    return {"data": data, "fetched_at": received_at, "source": source}
                errors.append(f"{source}: 표시 대상 항공편 자료가 비어 있습니다.")
                details.append(f"{source}: 표시 대상 항공편 자료가 비어 있습니다.")
                break
            except requests.RequestException as exc:
                problem = "연결이 지연되거나 끊겼습니다."
                detail = f"{problem} ({type(exc).__name__})"
            except GateFetchError as exc:
                problem = str(exc)
                detail = problem
            finally:
                if response is not None:
                    response.close()
            if attempt == 0 and retryable:
                time.sleep(1)
            else:
                errors.append(f"{source}: {problem}")
                details.append(f"{source}: {detail}")
                break
    # 보충 API가 실패해도 이번에 정상 수신한 1차 자료를 사용합니다.
    if primary_payload is not None:
        return primary_payload
    # 빈 응답으로 마지막 정상 게이트를 덮어쓰지 않습니다.
    failure = GateFetchError(" / ".join(errors) or "공항 자료를 받지 못했습니다.")
    failure.details = " / ".join(details)
    raise failure
class CentralGateHub:
    """한 서버 프로세스에 하나. 날짜별 저장소 + 수집 작업 한 개 + 잠금."""
    def __init__(self, api_key, fetcher, refresh_seconds=180, idle_seconds=90,
                 clock=None, wall_clock=None):
        self._api_key = api_key
        self._fetcher = fetcher
        self._refresh_seconds = refresh_seconds
        self._idle_seconds = idle_seconds
        self._clock = clock or time.monotonic
        self._wall_clock = wall_clock or (lambda: datetime.now(KST))
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._thread = None
        self._closed = False
        self._entries = {}
        self._fail_streaks = {}
        self._last_access = self._clock()
    def _read(self, search_date_str, include_data):
        if not re.fullmatch(r"\d{8}", search_date_str):
            raise ValueError("올바른 조회 날짜가 필요합니다.")
        with self._lock:
            if self._closed:
                raise RuntimeError("수집기가 종료되었습니다.")
            self._last_access = self._clock()
            valid_dates = {(self._wall_clock() + timedelta(days=i)).strftime("%Y%m%d") for i in (0, 1)}
            for old_date in list(self._entries):
                if old_date not in valid_dates and not self._entries[old_date]["updating"]:
                    del self._entries[old_date]
            if search_date_str not in valid_dates:
                raise ValueError("오늘 또는 내일 자료만 조회할 수 있습니다.")
            if search_date_str not in self._entries:
                self._entries[search_date_str] = {
                    "data": pd.DataFrame(columns=GATE_COLUMNS), "fetched_at": None,
                    "checked_at": None, "source": "", "error": "", "updating": False,
                    "next_due": self._clock(), "next_check_at": None, "version": 0,
                }
                self._wake.set()
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name="t2-central-gate", daemon=True)
                self._thread.start()
            entry = self._entries[search_date_str]
            result = {key: value for key, value in entry.items() if key not in {"data", "next_due"}}
            # 재접속 직후에도 오래된 표를 최신인 것처럼 보이지 않게 합니다.
            result["updating"] = entry["updating"] or entry["next_due"] <= self._clock()
            if include_data:
                result["data"] = entry["data"].copy(deep=True)
            return result
    def snapshot(self, search_date_str):
        return self._read(search_date_str, include_data=True)
    def status(self, search_date_str):
        # 화면 확인에는 큰 표를 복사하지 않고 상태 번호만 읽습니다.
        return self._read(search_date_str, include_data=False)
    def _run(self):
        while True:
            selected = None
            with self._lock:
                now = self._clock()
                if self._closed or now - self._last_access >= self._idle_seconds:
                    self._thread = None
                    return
                valid_dates = {(self._wall_clock() + timedelta(days=i)).strftime("%Y%m%d") for i in (0, 1)}
                candidates = [(date, entry) for date, entry in self._entries.items() if date in valid_dates]
                if candidates:
                    date, entry = min(candidates, key=lambda pair: pair[1]["next_due"])
                    if entry["next_due"] <= now:
                        entry["updating"] = True
                        entry["version"] += 1
                        selected = (date, entry)
                timeout = min(30.0, max(0.01, self._idle_seconds - (now - self._last_access)))
                if selected is None and candidates:
                    timeout = min(timeout, max(0.01, min(entry["next_due"] for _, entry in candidates) - now))
            if selected is None:
                self._wake.wait(timeout)
                self._wake.clear()
                continue
            date, entry = selected
            payload = None
            detail = ""
            started = self._clock()
            try:
                payload = self._fetcher(self._api_key, date)
                if payload["data"].empty:
                    raise GateFetchError("표시 대상 항공편 자료가 비어 있습니다.")
                # 처리와 검증까지 끝난 새 표만 한 번에 공개합니다.
                payload = {"data": payload["data"].copy(deep=True),
                           "fetched_at": payload["fetched_at"], "source": payload["source"]}
                problem = ""
            except GateFetchError as exc:
                payload = None
                problem = str(exc)
                detail = getattr(exc, "details", "")
            except Exception as exc:
                payload = None
                problem = f"게이트 자료 처리 중 오류가 발생했습니다. ({type(exc).__name__})"
            self._log_fetch_result(date, problem, detail or problem, self._clock() - started)
            with self._lock:
                if self._closed:
                    self._thread = None
                    return
                if payload is not None:
                    entry.update(payload)
                entry["checked_at"] = self._wall_clock()
                entry["next_due"] = self._clock() + self._refresh_seconds
                entry["next_check_at"] = entry["checked_at"] + timedelta(seconds=self._refresh_seconds)
                entry["error"] = problem
                entry["updating"] = False
                entry["version"] += 1
    def _log_fetch_result(self, date, problem, detail, elapsed):
        """조회 실패·복구를 Streamlit 로그에 한 줄씩 남깁니다. 화면에는 영향이 없습니다."""
        try:
            streak = self._fail_streaks.get(date, 0)
            stamp = f"{self._wall_clock():%Y-%m-%d %H:%M:%S}"
            if problem:
                streak += 1
                self._fail_streaks[date] = streak
                print(f"[게이트 실패] {stamp} 조회일 {date} · 연속 {streak}회 · {elapsed:.1f}초 · {detail}",
                      flush=True)
            elif streak:
                self._fail_streaks[date] = 0
                print(f"[게이트 복구] {stamp} 조회일 {date} · {streak}회 연속 실패 뒤 정상 수신 · {elapsed:.1f}초",
                      flush=True)
        except Exception:
            pass
    def adopt_backup(self, other):
        """이전 수집기의 마지막 정상 게이트를 넘겨받습니다. 넘겨받은 자료는 바로 새로 조회합니다."""
        lock = getattr(other, "_lock", None)
        if lock is None or not lock.acquire(timeout=2):
            return 0
        try:
            copied = {}
            for date, old in list(getattr(other, "_entries", {}).items()):
                data = old.get("data")
                if data is None or len(data) == 0 or old.get("fetched_at") is None:
                    continue
                copied[date] = (data.copy(deep=True), old["fetched_at"], old.get("source", ""))
        finally:
            lock.release()
        with self._lock:
            for date, (data, fetched_at, source) in copied.items():
                if date in self._entries:
                    continue
                self._entries[date] = {
                    "data": data.reindex(columns=GATE_COLUMNS, fill_value=""), "fetched_at": fetched_at,
                    "checked_at": None, "source": source, "error": "", "updating": False,
                    "next_due": self._clock(), "next_check_at": None, "version": 0,
                }
        return len(copied)
    def close(self):
        # 검사 종료나 명시적 서버 종료용입니다. 화면 버튼에서는 호출하지 않습니다.
        with self._lock:
            self._closed = True
            worker = self._thread
        self._wake.set()
        if worker is not None and worker is not threading.current_thread():
            worker.join(timeout=1)
# 가장 최근 수집기를 기억합니다. 이 함수의 내용을 바꾸면 기억이 초기화되므로 그대로 둡니다.
@st.cache_resource(show_spinner=False)
def get_gate_hub_registry():
    return {"hub": None, "lock": threading.Lock()}
def find_running_gate_hub(current):
    """기억된 수집기가 없을 때 메모리에 남아 있는 이전 수집기를 찾습니다."""
    import gc
    best, best_time = None, None
    for obj in gc.get_objects():
        try:
            if obj is current or type(obj).__name__ != "CentralGateHub" or not hasattr(obj, "_entries"):
                continue
            times = [e.get("fetched_at") for e in list(obj._entries.values()) if e.get("fetched_at") is not None]
            if times and (best_time is None or max(times) > best_time):
                best, best_time = obj, max(times)
        except Exception:
            continue
    return best
@st.cache_resource(show_spinner=False)
def get_central_gate_hub(api_key, engine_version):
    hub = CentralGateHub(api_key, fetch_gate_payload, refresh_seconds=GATE_REFRESH_SECONDS)
    # 수집기를 새로 만들 때 이전 수집기의 마지막 정상 게이트를 넘겨받아 빈 표가 나오지 않게 합니다.
    try:
        registry = get_gate_hub_registry()
        with registry["lock"]:
            previous = registry["hub"] or find_running_gate_hub(hub)
            if previous is not None and previous is not hub:
                count = hub.adopt_backup(previous)
                print(f"[게이트 수집기] {datetime.now(KST):%Y-%m-%d %H:%M:%S} 새 수집기 시작 · "
                      f"이전 게이트 {count}일치 넘겨받음", flush=True)
            registry["hub"] = hub
    except Exception:
        pass
    return hub
def configure_gate_refresh(hub, refresh_seconds):
    """메모리에 남은 수집기도 백업을 유지한 채 새 주기로 전환합니다."""
    with hub._lock:
        old_seconds = hub._refresh_seconds
        if old_seconds == refresh_seconds:
            return
        hub._refresh_seconds = refresh_seconds
        now = hub._clock()
        wall_now = hub._wall_clock()
        for entry in hub._entries.values():
            if entry["checked_at"] is not None and not entry["updating"]:
                entry["next_due"] = max(now, entry["next_due"] + refresh_seconds - old_seconds)
                entry["next_check_at"] = wall_now + timedelta(seconds=entry["next_due"] - now)
                entry["version"] += 1
    hub._wake.set()


def install_shared_screen_updates(hub, search_date_str, shown_version):
    rendered_minute = datetime.now(KST).strftime("%Y%m%d%H%M")
    # 운영 버전 Streamlit 1.62.0의 자동 갱신 기능을 사용합니다.
    @st.fragment(run_every=SCREEN_CHECK_SECONDS)
    def screen_clock():
        # 분/날짜가 바뀌면 기존 시간 표시와 필터도 갱신합니다.
        if datetime.now(KST).strftime("%Y%m%d%H%M") != rendered_minute:
            st.rerun()
        if hub is not None and hub.status(search_date_str)["version"] != shown_version:
            st.rerun()
    screen_clock()

if "toast_msg" in st.session_state:
    st.toast(st.session_state["toast_msg"], icon="✅")
    del st.session_state["toast_msg"]
st.markdown("""
    <style>
    .main .block-container { padding-top: 0px !important; padding-bottom: 0px !important; margin-top: -15px !important; }
    div[data-testid="stVerticalBlock"] { gap: 0px !important; }
    .element-container { margin-bottom: 0px !important; }
    iframe { margin-bottom: 0px !important; min-height: 45px !important; }
    section[data-testid="stSidebar"] div[data-testid="stSidebarUserContent"] { padding-top: 0rem !important; margin-top: -2.5rem !important; }
    
    .file-box { background-color:#f0f7ff; padding:15px; border-radius:5px; margin-bottom:15px; border: 1px solid #3b82f6; display: block; overflow: visible; }
    .file-item { font-size:13px; margin: 0 0 6px 10px !important; line-height: 1.5 !important; color: #1f2937; }
    
    .merged-table { width: 100%; border-collapse: collapse; text-align: center; margin-bottom: 0px !important; }
    .merged-table tr { border: none !important; } 
    .merged-table th { background-color: #f8f9fa !important; border: 1px solid #dee2e6 !important; padding: 4px; font-weight: bold; }
    .merged-table td { border: 1px solid #dee2e6 !important; padding: 3px; vertical-align: middle; font-weight: bold !important; }
    .sum-cell { font-weight: bold; color: #1E3A8A; }
    .merged-table td.group-top { border-top: 2px solid #1E3A8A !important; }
    @media screen {
        .merged-table tr.flt-hit td:not(.sum-cell) { box-shadow: inset 0 3px 0 #E11D48, inset 0 -3px 0 #E11D48; }
        .merged-table tr.flt-hit:not(.flt-keepbg) td:not(.sum-cell) { background-color: #FFE4E6 !important; }
        .merged-table tr.flt-hit td:first-child { box-shadow: inset 3px 0 0 #E11D48, inset 0 3px 0 #E11D48, inset 0 -3px 0 #E11D48; }
        .merged-table tr.flt-hit td:nth-child(5) { box-shadow: inset -3px 0 0 #E11D48, inset 0 3px 0 #E11D48, inset 0 -3px 0 #E11D48; }
    }
    
    .total-banner { background-color: #f0f7ff !important; padding: 4px 8px !important; border-radius: 8px; text-align: center; border: 1px solid #3b82f6; margin-bottom: 2px; margin-top: 2px; }
    .carrier-banner { background-color: #ffffff !important; padding: 4px; border-radius: 8px; text-align: center; border: 1px solid #3b82f6; margin-bottom: 4px; display: flex; justify-content: center; gap: 20px; }
    .carrier-item { font-size: 14px; font-weight: bold; }
    .print-row { display: flex; flex-direction: row; gap: 15px; width: 100%; }
    .print-col { flex: 1; min-width: 0; }
    
    @media print {
        .no-print, header, footer, [data-testid="stSidebar"], [data-testid="stHeader"], [data-testid="stToolbar"], iframe, .icon-container { display: none !important; }
        html, body { height: auto !important; min-height: auto !important; width: 1024px !important; min-width: 1024px !important; padding: 0 !important; margin: 0 !important; }
        .appview-container, .main, .block-container, .element-container { padding: 0 !important; margin: 0 !important; width: 1024px !important; max-width: 1024px !important; }
        div[data-testid="stVerticalBlock"] { gap: 0 !important; }
        body { zoom: 75%; }
        .print-row { display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important; width: 100% !important; justify-content: space-between !important; }
        .print-col { flex: 1 1 48% !important; width: 48% !important; }
        table { page-break-inside: auto; margin-bottom: 0px !important; width: 100% !important; }
        tr { page-break-inside: avoid; page-break-after: auto; }
        thead { display: table-header-group; }
        @page { size: A4; margin-top: 12mm !important; margin-bottom: 12mm !important; margin-left: 10mm !important; margin-right: 10mm !important; }
        @page :first { margin-top: 0mm !important; }
    }
    </style>
""" + (XMAS_SNOW_HTML if XMAS_MODE else ""), unsafe_allow_html=True)
def clean_flight_no(val):
    if pd.isna(val): return ""
    val = str(val).strip().replace(" ", "").upper()
    match = re.match(r'([A-Z]+)(\d+)', val)
    if match: return f"{match.group(1)}{int(match.group(2)):03d}"
    return val
IATA_CITY_MAP = {
    "LIS": "리스본", "HFE": "허페이", "KUH": "쿠시로", "KIX": "간사이", "NRT": "나리타", "HKG": "홍콩", 
    "TSN": "톈진", "CTS": "삿포로", "MFM": "마카오", "AKL": "오클랜드", "UKB": "고베", "KOJ": "가고시마",
    "DLC": "다롄", "LHR": "런던", "BUD": "부다페스트", "CDG": "파리", "PEK": "베이징", "NGO": "나고야", 
    "YNZ": "옌청", "PVG": "푸동", "CGQ": "창춘", "KIJ": "니가타", "LAX": "로스앤젤레스", "HND": "하네다",
    "JFK": "뉴욕", "ATL": "애틀랜타", "DTW": "디트로이트", "SEA": "시애틀", "SFO": "샌프란시스코", "FRA": "프랑크푸르트", 
    "FCO": "로마", "BKK": "방콕", "SGN": "호치민", "HAN": "하노이", "MNL": "마닐라", "CEB": "세부",
    "SIN": "싱가포르", "SYD": "시드니", "BNE": "브리즈번", "TPE": "타이베이", "CAN": "광저우", "TAO": "칭다오", 
    "FUK": "후쿠오카", "OKA": "오키나와", "MSP": "미니애폴리스", "DFW": "댈러스", "ORD": "시카고", "YVR": "밴쿠버",
    "YYZ": "토론토", "AMS": "암스테르담", "IST": "이스탄불", "DXB": "두바이", "CJU": "제주", "PUS": "부산", 
    "HNL": "호놀룰루", "BOS": "보스턴", "IAD": "워싱턴", "LAS": "라스베이거스", "MUC": "뮌헨", "PRG": "프라하",
    "ZRH": "취리히", "VIE": "빈", "MAD": "마드리드", "BCN": "바르셀로나", "MXP": "밀라노", "DEL": "델리", 
    "BOM": "뭄바이", "CGK": "자카르타", "DPS": "덴파사", "PNH": "프놈펜", "REP": "씨엠립", "VTE": "비엔티안",
    "DAD": "다낭", "CXR": "나트랑", "PQC": "푸꾸옥", "HKT": "푸켓", "CNX": "치앙마이", "RGN": "양곤", 
    "KUL": "쿠알라룸푸르", "BKI": "코타키나발루", "PEN": "페낭", "GUM": "괌", "SPN": "사이판", "ROR": "팔라우", 
    "UBN": "울란바토르", "KTI": "떼조", "TAE": "대구", "SHE": "심양", "HRB": "하얼빈", "SZX": "선전", "SLC": "솔트레이크시티",
    "NGS": "나가사키", "YNJ": "옌지", "TAS": "타슈켄트", "ALA": "알마티", "TFU": "청두", "KMQ": "고마츠",
    "HGH": "항저우", "NKG": "난징", "XIY": "시안", "FOC": "푸저우", "CGO": "정저우", "CKG": "충칭",
    "CSX": "장사", "KMG": "쿤밍", "DYG": "장가계", "KTM": "카트만두", "CRK": "클라크필드", "SDJ": "센다이",
    "OKJ": "오카야마", "AOJ": "아오모리", "WUH": "우한", "XMN": "샤먼", "KMI": "미야자키",  "KMJ": "구마모토", "OSL": "오슬로",
    "ARN": "스톡홀름", "MRS": "마르세유", "SHM": "시라하마", "OIT": "오이타", "HNA": "하나마키", "TOY": "도야마", "EVN": "쯔바르트노츠",
}
def format_route(val):
    val = str(val).strip().upper()
    if val in IATA_CITY_MAP: return f"{IATA_CITY_MAP[val]}({val})"
    match = re.search(r'^(.*?)\s*\((.*?)\)$', val)
    if match:
        part1, part2 = match.group(1).strip(), match.group(2).strip().upper()
        if re.match(r'^[A-Z]{3}$', part2):
            city = IATA_CITY_MAP.get(part2, part1) if not part1 or re.match(r'^[a-zA-Z/]+$', part1) else part1
            return f"{city}({part2})" if city else f"({part2})"
    if '/' in val: val = val.split('/')[0].strip()
    val_upper = val.upper()
    if re.match(r'^[A-Z]{3}$', val_upper):
        city = IATA_CITY_MAP.get(val_upper, "")
        return f"{city}({val_upper})" if city else val_upper
    return val
def build_flight_search_extra(all_rows, shown_rows, target_date, now_kst):
    """편명검색용: 그날 자료 중 표에 없는 편(지난 편·조회 시간대 밖) 목록을 JSON으로 만듭니다. 실패하면 빈 목록."""
    try:
        shown = set(shown_rows['편명'].astype(str))
        items = []
        for _, r in all_rows.iterrows():
            flight = str(r.get('편명', '') or '').strip()
            if not flight or flight in shown:
                continue
            t = str(r.get('시간', '') or '').strip()
            g = pd.to_numeric(r.get('게이트', ''), errors='coerce')
            gate = str(int(g)) if pd.notna(g) and g > 0 else '-'
            passed = False
            m = re.fullmatch(r'(\d{1,2}):(\d{2})', t)
            if m:
                passed = target_date.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0) <= now_kst
            items.append({"f": flight, "t": t, "g": gate, "o": str(r.get('출발지', '') or ''),
                          "p": str(r.get('p_display', '') or ''), "c": str(r.get('취소표시', '') or ''),
                          "s": "이미 도착 · 표에서 내려감" if passed else "조회 시간대 밖이라 안 보임"})
        items.sort(key=lambda x: x["t"])
        return json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    except Exception:
        return "[]"
def generate_table_html(df, title, count, color, opt_airline, opt_peak, opt_incoming, font_size, target_date, now_kst):
    display_title = f"{title} ({count:,}명)"
    html_parts = [f"<div class='print-col'><h3 style='text-align:center; color:{color}; font-size:16px; margin-top:2px; margin-bottom:5px;'>{display_title}</h3>"]
    
    if df.empty: 
        html_parts.append("<div style='text-align:center; padding:20px; border:1px solid #ddd;'>데이터 없음</div></div>")
        return "".join(html_parts)
    
    df = df.sort_values('시간').reset_index(drop=True)
    
    html_parts.append("""
    <style>
    .icon-container { position: absolute; right: 2px; width: 28px; height: 18px; border-bottom: 1.5px solid #333333; overflow: hidden; }
    .icon-container svg { display: block; }
    .plane-landing { position: absolute; bottom: 0.5px; line-height: 0; color: #333333; animation: landing-anim 2.5s ease-in-out infinite; }
    @keyframes landing-anim { 0% { transform: translate(-15px, -12px) rotate(25deg); } 35% { transform: translate(1px, 0px) rotate(0deg); } 70% { transform: translate(12px, 0px) rotate(0deg); } 100% { transform: translate(27px, 0px) rotate(0deg); } }
    .plane-landed { position: absolute; bottom: 0.5px; line-height: 0; left: 50%; transform: translateX(-50%); color: #333333; }
    .pax-cell-container { position: relative; display: flex; align-items: center; justify-content: center; width: 100%; min-height: 20px; padding-right: 40px; }
    @media print { .icon-container { display: none !important; } }
    </style>
    """)
    
    if XMAS_MODE:
        html_parts.append("<style>.icon-container.xmas-box { height: 21px; width: 32px; }</style>")
    html_parts.append(f'<table class="merged-table" style="font-size: {font_size}px !important;"><thead><tr>')
    html_parts.append(f'<th style="width:14%; font-size:{font_size}px !important;">시간</th><th style="width:17%; font-size:{font_size}px !important;">편명</th><th style="font-size:{font_size}px !important;">출발지</th><th style="width:14%; font-size:{font_size}px !important;">게이트</th><th style="width:15%; font-size:{font_size}px !important;">승객</th><th style="width:12%; font-size:{font_size}px !important;">합계</th></tr></thead><tbody>')
    
    df['hour_val'] = df['시간'].astype(str).str.extract(r'^(\d{1,2})').fillna(0).astype(int)
    hour_counts = df['hour_val'].value_counts().sort_index()
    hour_sums = df.groupby('hour_val')['p_val'].sum()
    processed_hours = set()
    
    records = df.to_dict('records')
    for row in records:
        current_h = row['hour_val']
        flt = str(row['편명']).upper()
        row_style_css, text_style = "", ""
        
        is_past_20_mins, is_blinking, is_landing, is_landed = False, False, False, False
        cancel_text = str(row.get('취소표시', '') or '')
        
        try:
            time_parts = str(row['시간']).split(':')
            if len(time_parts) == 2:
                flight_dt = target_date.replace(hour=int(time_parts[0]), minute=int(time_parts[1]), second=0, microsecond=0)
                diff_mins = (now_kst - flight_dt).total_seconds() / 60.0
                if diff_mins >= 20: is_past_20_mins = True  
                elif 0 <= diff_mins < 10: is_blinking = True; is_landing = True       
                elif 10 <= diff_mins < 20: is_landed = True        
        except: pass
            
        phase = arrival_phase(row.get('운항상태', ''))
        if phase and not is_past_20_mins:
            is_landing, is_landed = (phase == "landing"), (phase == "landed")
            # 착륙 중일 때만 형광 강조합니다(시간 기준과 같은 의미).
            is_blinking = is_landing
        if cancel_text:
            is_blinking, is_landing, is_landed = False, False, False
        if is_past_20_mins:
            text_style = " text-decoration: line-through; text-decoration-color: black; color: #6B7280;"
            row_style_css = "background-color: #F9FAFB;" 
        elif cancel_text:
            text_style = " color: #9CA3AF;"
            row_style_css = "background-color: #F3F4F6;"
        elif opt_incoming and is_blinking: row_style_css = "background-color: #FFFF00;"
        else:
            if opt_airline:
                if flt.startswith("DL"): row_style_css = "background-color: #E3F2FD;" 
                elif flt.startswith("OZ"): row_style_css = "background-color: #FDF4F7;" 
            elif opt_peak:
                if current_h in [16, 17, 18]: row_style_css = ["background-color: #F4FAFD;", "background-color: #FFFDF0;", "background-color: #FFF5F8;"][current_h-16] 
            else: row_style_css = "background-color: #ffffff;"
                
        # 시간대(합계 구간)가 바뀌는 첫 줄 위에 굵은 선을 그어 구간 경계를 표시합니다(표의 첫 구간은 제외).
        # (칸에 직접 쓴 !important 스타일은 Streamlit이 지우므로, 줄 표시는 클래스 group-top + 위쪽 스타일 블록으로 그립니다.)
        is_group_top = bool(current_h not in processed_hours and processed_hours)
        td_class = ' class="group-top"' if is_group_top else ""
        td_style = f'{td_class} style="{row_style_css} font-size: {font_size}px !important; font-weight: bold !important;{text_style}"'
        
        시간_val, 편명_val, 출발지_val, 게이트_val = html.escape(str(row["시간"])), html.escape(str(row["편명"])), html.escape(str(row.get("출발지", ""))), html.escape(str(row["게이트"]))
        pax_text = str(row.get("p_display", ""))
        pax_content = html.escape(pax_text)
        need_check = bool(row.get('_확인필요', False))
        
        if need_check:
            pax_content = '<span style="color: #DC2626; font-size: 0.85em; white-space: nowrap;">확인필요</span>'
        elif pax_text and (is_landing or is_landed):
            plane_svg = '<svg viewBox="0 0 24 24" width="16" height="15" fill="currentColor"><path d="M22,12 c0,1.1 -0.9,2 -2,2 H15 l-4,5 h-2 l2.5,-5 H6 l-2.5,2.5 H2 l1.5,-3.5 C3.2,12.7 3.2,11.3 3.5,11 L2,7.5 h1.5 l2.5,2.5 h5.5 l-2.5,-5 h2 l4,5 h5 c1.1,0 2,0.9 2,2 z" /></svg>'
            icon_box_style = ""
            if XMAS_MODE:
                plane_svg = xmas_plane_svg(20, 20, kind=("sleigh" if "동편" in title else "plane"))
                icon_box_style = ' xmas-box'
            icon_div = f'<div class="icon-container{icon_box_style}"><div class="{"plane-landing" if is_landing else "plane-landed"}">{plane_svg}</div></div>'
            pax_content = f'<div class="pax-cell-container"><span>{html.escape(pax_text)}</span> {icon_div}</div>'
        if cancel_text:
            게이트_val = f'<span style="color: #DC2626;">{html.escape(cancel_text)}</span>'
        html_parts.append(f'<tr><td{td_style}>{시간_val}</td><td{td_style}>{편명_val}</td><td{td_style}>{출발지_val}</td><td{td_style}>{게이트_val}</td><td{td_style}>{pax_content}</td>')
        
        if current_h not in processed_hours:
            html_parts.append(f'<td rowspan="{hour_counts[current_h]}" class="sum-cell{' group-top' if is_group_top else ''}" style="background-color: #ffffff !important; font-size: {font_size + 1}px !important; font-weight: bold !important;"><div style="position: relative; z-index: 10;">{hour_sums[current_h]:,}</div></td>')
            processed_hours.add(current_h)
        html_parts.append('</tr>')
        
    html_parts.append('</tbody></table></div>')
    return "".join(html_parts)
with st.sidebar:
    file_list_placeholder = st.container()
    st.divider()
    today_ui_str = f"오늘 ({now_kst_time.strftime('%y')}년 {now_kst_time.month}월 {now_kst_time.day}일)"
    tomorrow_ui_str = f"내일 ({(now_kst_time + timedelta(days=1)).strftime('%y')}년 {(now_kst_time + timedelta(days=1)).month}월 {(now_kst_time + timedelta(days=1)).day}일)"
    
    # 주소 끝에 ?date=tomorrow 가 붙어 들어오면 '내일'로 시작합니다(그 외·읽기 실패 시 오늘).
    date_index = 0
    try:
        if str(st.query_params.get("date", "")).strip().lower() == "tomorrow":
            date_index = 1
    except Exception:
        date_index = 0
    date_option = st.radio("📅 확인할 게이트 날짜 선택", [today_ui_str, tomorrow_ui_str], index=date_index)
    
    target_date = (now_kst_time + timedelta(days=1)) if "내일" in date_option else now_kst_time
    target_date_str = target_date.strftime("%Y-%m-%d")
        
    display_date_str = target_date.strftime("%Y년 %m월 %d일")
    api_target_date_str = target_date.strftime("%Y%m%d")
    
    st.divider()
    
    # 주소 끝에 ?date=tomorrow 로 들어오면 '첨두시간 색상 표시'로 시작합니다(그 외에는 기존대로 형광색).
    vis_index = 1 if date_index == 1 else 2
    vis_option = st.radio("🎨 시각화 옵션", ["✈ 항공사별 색상 표시 (DL)", "⏰ 첨두시간 색상 표시 (16~18시)", "곧 들어오는 비행기 표시 (형광색)", "적용 안 함"], index=vis_index)
    opt_airline = (vis_option == "✈ 항공사별 색상 표시 (DL)")
    opt_peak = (vis_option == "⏰ 첨두시간 색상 표시 (16~18시)")
    opt_incoming = (vis_option == "곧 들어오는 비행기 표시 (형광색)")
    
    current_hour = now_kst_time.hour
    default_start_hour = max(0, current_hour - 1) if "오늘" in date_option else 0
    time_range = st.slider("조회 시간대 (시)", 0, 24, (default_start_hour, 24))
    base_font_size = st.slider("🔠 표 글자 조절 (px)", min_value=13, max_value=18, value=16, step=1)
    
    st.divider()
    st.header("🛠️ 내일 승객 수 안뜨면 눌러주세요")
    if st.button("🔌 승객 자료 연결 다시 시도", use_container_width=True, type="secondary"):
        load_sheet_values.clear()
        get_spreadsheet.clear()
        get_gspread_client.clear()
        st.session_state["toast_msg"] = "승객 자료 연결을 다시 시도합니다."
        st.rerun()
# 게이트 조회는 중앙 수집기만 수행합니다. 새 접속도 같은 백업을 읽습니다.
gate_hub = None
gate_status = {"data": pd.DataFrame(columns=GATE_COLUMNS), "fetched_at": None,
               "checked_at": None, "source": "", "error": "", "updating": False,
               "next_check_at": None, "version": -1}
try:
    gate_api_key = unquote(str(st.secrets["api"]["service_key"]).strip())
    if not gate_api_key:
        raise ValueError("empty key")
    gate_hub = get_central_gate_hub(gate_api_key, GATE_ENGINE_VERSION)
    configure_gate_refresh(gate_hub, GATE_REFRESH_SECONDS)
    gate_status = gate_hub.snapshot(api_target_date_str)
except Exception:
    gate_status["error"] = "공항 연결 설정을 확인하지 못했습니다. 사이트의 기존 연결키 설정을 확인해 주세요."
df_g = gate_status["data"]
if "운항상태" not in df_g.columns:
    df_g = df_g.assign(운항상태="")
if "공항명" not in df_g.columns:
    df_g = df_g.assign(공항명="")
with st.spinner("⏳ 승객 자료를 확인하는 중입니다..."):
    full_pax_df = load_pax_data()
    full_files_df = load_file_list()
fetched_at = gate_status["fetched_at"]
if fetched_at is not None:
    # 새 게이트를 받는 중이면 상자 대신 이 줄 끝에 작게 표시합니다(표가 위아래로 움직이지 않게).
    checking_note = " · :blue[🔄 새 게이트 확인 중]" if (gate_status["updating"] and not df_g.empty and not gate_status["error"]) else ""
    st.caption(f"게이트 정상 수신: {fetched_at:%Y-%m-%d %H:%M:%S} · 약 {GATE_REFRESH_SECONDS // 60}분마다 갱신{checking_note}")
if gate_status["updating"]:
    if df_g.empty:
        st.info("⏳ 공항에서 첫 게이트 자료를 받고 있습니다. 받는 즉시 자동으로 표시합니다.")
    elif gate_status["error"]:
        st.warning(f"⚠️ 게이트 연결 재시도 중 · 마지막 정상 수신 {fetched_at:%Y-%m-%d %H:%M:%S}. 현재 게이트와 다를 수 있습니다.")
elif gate_status["error"]:
    if not df_g.empty:
        st.warning(f"⚠️ 게이트 갱신 실패 · 마지막 정상 수신 {fetched_at:%Y-%m-%d %H:%M:%S}. 현재 게이트와 다를 수 있습니다.")
    else:
        st.warning("선택한 날짜의 게이트 자료를 아직 받지 못했습니다. 내일 자료는 아직 제공되지 않았을 수도 있습니다.")
    with st.expander("게이트 연결 상태"):
        st.write(gate_status["error"])
        if gate_status["next_check_at"] is not None:
            st.caption(f"다음 자동 조회 예정: {gate_status['next_check_at']:%H:%M:%S}")
elif df_g.empty:
    st.info("⏳ 게이트 자료를 준비 중입니다. 잠시 후 자동으로 표시합니다.")
if not full_pax_df.empty: saved_pax_df = full_pax_df[full_pax_df['조회일자'] == target_date_str]
else: saved_pax_df = pd.DataFrame()
if not full_files_df.empty: saved_files = full_files_df[full_files_df['조회일자'] == target_date_str]['파일명'].tolist()
else: saved_files = []
with file_list_placeholder:
    if not saved_pax_df.empty:
        with st.expander("✅ 현재 공유중인 승객 데이터 목록", expanded=True):
            if saved_files:
                for fname in saved_files: st.markdown(f"<p class='file-item'>• {html.escape(str(fname))}</p>", unsafe_allow_html=True)
            else: st.markdown("<p class='file-item'>• 데이터 적용 완료</p>", unsafe_allow_html=True)
st.markdown(f"""
    <style>
    .merged-table, .merged-table th, .merged-table td {{ font-size: {base_font_size}px !important; font-weight: bold !important; }}
    .sum-cell {{ font-size: {base_font_size + 1}px !important; font-weight: bold !important; }}
    </style>
""", unsafe_allow_html=True)
p_all = [saved_pax_df] if not saved_pax_df.empty else []
if not p_all or df_g.empty:
    if XMAS_MODE:
        _t_style = ' style="display:inline-block; vertical-align:-6px;"'
        _t_left = xmas_plane_svg(36, 36, _t_style, kind="sleigh")
        _t_right = xmas_plane_svg(36, 36, _t_style, kind="plane")
        st.markdown(f"<h2 style='text-align: center;'>{_t_left} T2 보안검색 환승부 잡지 (실시간 연동) {_t_right}</h2>", unsafe_allow_html=True)
    else:
        st.markdown("<h2 style='text-align: center;'>✈ T2 보안검색 환승부 잡지 (실시간 연동) ✈</h2>", unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    
    if not p_all:
        st.warning("📂 **[승객 데이터 누락]** 아직 구글 시트에 공유된 승객수 엑셀 파일이 없습니다. [데이터 업로드] 사이트에서 해당 날짜의 엑셀 파일을 먼저 저장해 주세요.")
else:
    df_p = pd.concat(p_all)
    if '편명' not in df_p.columns:
        st.sidebar.error("🚨 [구글 시트 오류] 시트 상단에 '편명' 컬럼이 없거나 이름이 잘못되었습니다.")
        df_p['편명'] = ""
        
    df_p = df_p.drop_duplicates(['편명'])
    # 지연편(KE036Y·OZ324D처럼 끝에 알파벳): 엑셀에 같은 편명이 있으면 그 승객수를 씁니다.
    # 엑셀엔 숫자 편명(OZ324)만 있으면 그 줄과 이어 표에 남기되, 승객 칸은 '확인필요'로 두고 합계에서 뺍니다.
    pax_names = set(df_p['편명'].astype(str))
    gate_keys, gate_checks = [], []
    for name in df_g['편명'].astype(str):
        base = re.sub(r'(\d)[A-Z]$', r'\1', name)
        if base == name or name in pax_names:
            gate_keys.append(name); gate_checks.append(False)
        else:
            gate_keys.append(base); gate_checks.append(True)
    df_g = df_g.assign(_편명키=gate_keys, _확인필요=gate_checks)
    final = pd.merge(df_g, df_p.rename(columns={'편명': '_편명키'}), on='_편명키', how='inner', suffixes=('_api', '_pax'))
    if '승객수' in final.columns:
        final.loc[final['_확인필요'], '승객수'] = ""
    final = final.drop(columns=['_편명키'])
    
    if '출발지_pax' in final.columns:
        cond_empty = final['출발지_pax'].isna() | (final['출발지_pax'].astype(str).str.strip() == '')
        final['출발지'] = np.where(cond_empty, final['출발지_api'], final['출발지_pax'])
    else: final['출발지'] = final['출발지_api']
        
    if '출발지' in final.columns:
        final['출발지'] = final['출발지'].apply(format_route)
        final = final[~final['출발지'].astype(str).str.contains('PUS|김해|부산', case=False, na=False)]
        if '출발지_api' in final.columns and '공항명' in final.columns:
            final['출발지'] = [add_airport_name(r, c, n) for r, c, n in zip(final['출발지'], final['출발지_api'], final['공항명'])]
    
    if not final.empty:
        if '승객수' not in final.columns:
            final['승객수'] = 0
            
        final['p_val'] = pd.to_numeric(final['승객수'], errors='coerce').fillna(0).astype(int)
        final['취소표시'] = final['운항상태'].apply(cancel_status) if '운항상태' in final.columns else ""
        final.loc[final['취소표시'] != "", 'p_val'] = 0
        
        def format_pax_display(val):
            if pd.isna(val) or str(val).strip() == '': return ""
            try: return f"{int(float(str(val).replace(',', '').strip())):,}"
            except: return ""
                
        final['p_display'] = final['승객수'].apply(format_pax_display)
        final.loc[final['_확인필요'], 'p_display'] = "확인필요"
        final['hour'] = final['시간'].astype(str).str.extract(r'^(\d{1,2})').fillna(0).astype(int)
        # 편명검색용으로 시간대·40분 정리 전의 그날 전체 목록을 따로 둡니다(표·합계에는 영향 없음).
        search_all = final.copy()
        final = final[(final['hour'] >= time_range[0]) & (final['hour'] <= time_range[1])]
        
        # ⭐ [스마트 슬라이더 연동 40분 삭제 로직] 
        if time_range[0] >= default_start_hour:
            def calc_diff_mins(t_str):
                try:
                    time_parts = str(t_str).split(':')
                    if len(time_parts) == 2:
                        flight_dt = target_date.replace(hour=int(time_parts[0]), minute=int(time_parts[1]), second=0, microsecond=0)
                        return (now_kst_time - flight_dt).total_seconds() / 60.0
                except:
                    pass
                return 0.0
            final['diff_mins'] = final['시간'].apply(calc_diff_mins)
            final = final[final['diff_mins'] < 40]
        
    if not final.empty:
        if '출구' not in final.columns: final['출구'] = ""
        final['g_num'] = pd.to_numeric(final['게이트'], errors='coerce').fillna(0)
        
        cond_gnum_valid = final['g_num'] > 0
        cond_west_gate = cond_gnum_valid & (final['g_num'] <= 250)
        cond_exit_A = final['출구'].astype(str).str.strip().str.upper() == 'A'
        
        final['구역'] = np.where(cond_gnum_valid, np.where(cond_west_gate, '서편', '동편'), np.where(cond_exit_A, '서편', '동편'))
        final['게이트'] = np.where(cond_gnum_valid, final['g_num'].astype(int).astype(str), '-')
        if '취소표시' not in final.columns: final['취소표시'] = ""
        
        total_p = final['p_val'].sum()
        def c_sum(c): return final[final['편명'].str.startswith(c, na=False)]['p_val'].sum()
        ke_s, oz_s, dl_s = c_sum('KE'), c_sum('OZ'), c_sum('DL')
        # 2026-12-17 아시아나가 대한항공(KE)으로 통합되어 OZ는 승객이 있을 때만 보여 줍니다.
        oz_item = f'<span class="carrier-item">OZ: <span style="color:#1E3A8A;">{oz_s:,}</span>명</span>' if oz_s > 0 else ''
        flt_extra_json = build_flight_search_extra(search_all, final, target_date, now_kst_time)
        
        st.iframe(
            """
            <style>
            body { margin: 0; padding: 0; overflow: hidden; display: flex; gap: 10px; flex-wrap: wrap; row-gap: 6px; align-content: flex-start; }
            .custom-btn { background-color: white; border: 1px solid #dcdcdc; color: #31333f; padding: 6px 15px; font-size: 14px; border-radius: 6px; cursor: pointer; font-family: sans-serif; box-shadow: 0px 1px 3px rgba(0,0,0,0.1); }
            .custom-btn:hover { border-color: #ff4b4b; color: #ff4b4b; }
            .legend { flex: 1; max-width: 480px; min-width: 300px; height: 34px; align-self: center; display: grid; grid-template-columns: repeat(3, 1fr); margin-left: auto; border: 1px solid #dee2e6; border-radius: 6px; overflow: hidden; font-family: sans-serif; font-size: 13px; font-weight: bold; color: #31333f; }
            .legend-cell { display: flex; align-items: center; justify-content: center; gap: 6px; white-space: nowrap; overflow: hidden; border-left: 1px solid #dee2e6; padding: 0 6px; }
            .legend-cell:first-child { border-left: none; }
            .legend-landing { background-color: #FFFF00; }
            .legend-plane { position: relative; display: inline-block; width: 24px; height: 15px; border-bottom: 1.5px solid #333333; overflow: hidden; color: #333333; flex: none; }
            .legend-plane span { position: absolute; bottom: 0.5px; left: 50%; transform: translateX(-50%); line-height: 0; }
            .legend-plane svg { display: block; }
            .legend-plane .moving { left: 0; transform: none; animation: legend-landing 2.5s ease-in-out infinite; }
            @keyframes legend-landing { 0% { transform: translate(-14px, -10px) rotate(25deg); } 35% { transform: translate(1px, 0px) rotate(0deg); } 70% { transform: translate(10px, 0px) rotate(0deg); } 100% { transform: translate(24px, 0px) rotate(0deg); } }
            .legend-strike { text-decoration: line-through; color: #6B7280; }
            @media (max-width: 900px) { .legend { font-size: 11.5px; } .legend-cell { gap: 4px; padding: 0 3px; } .legend-plane { width: 20px; } }
            @media (max-width: 740px) { .legend { font-size: 10.5px; } .legend-cell { gap: 3px; padding: 0 2px; } .legend-plane { width: 18px; } }
            .flt-search { align-self: center; display: flex; align-items: center; gap: 6px; flex: none; margin-left: 4px; font-family: sans-serif; }
            .flt-search label { font-size: 16px; font-weight: bold; color: #31333f; white-space: nowrap; }
            .flt-box { position: relative; }
            .flt-box input { width: 96px; height: 34px; box-sizing: border-box; border: 1px solid #dcdcdc; border-radius: 6px; padding: 0 26px 0 9px; font-size: 14px; font-family: sans-serif; color: #31333f; outline: none; box-shadow: 0px 1px 3px rgba(0,0,0,0.05); }
            .flt-box input::placeholder { color: #b0b4bb; }
            .flt-box input:focus { border-color: #2563EB; }
            #flt-x { position: absolute; right: 3px; top: 50%; transform: translateY(-50%); width: 22px; height: 22px; border: none; background: transparent; color: #9CA3AF; font-size: 13px; line-height: 1; cursor: pointer; padding: 0; display: none; }
            #flt-x:hover { color: #E11D48; }
            #flt-n { font-size: 12px; color: #6B7280; white-space: nowrap; min-width: 26px; }
            #flt-more { display: none; flex: 1 1 100%; order: 10; box-sizing: border-box; background: #FFF1F2; border: 1px solid #FDA4AF; border-radius: 6px; padding: 4px 10px; font-family: sans-serif; font-size: 14px; font-weight: bold; color: #31333f; }
            .flt-more-row { line-height: 24px; }
            .flt-more-tag { color: #E11D48; }
            .flt-more-etc { font-size: 12px; color: #6B7280; font-weight: normal; }
            .side-pick { align-self: center; display: inline-flex; flex: none; border: 1px solid #1E3A8A; border-radius: 6px; overflow: hidden; font-family: sans-serif; box-shadow: 0px 1px 3px rgba(0,0,0,0.1); }
            .side-pick button { border: none; background: white; color: #1E3A8A; font-size: 13px; font-weight: bold; padding: 0 8px; height: 32px; cursor: pointer; font-family: sans-serif; }
            .side-pick button + button { border-left: 1px solid #1E3A8A; }
            .side-pick button.on { background: #1E3A8A; color: white; }
            @media (max-width: 800px) { body { flex-wrap: wrap; row-gap: 6px; align-content: flex-start; } .legend { flex: 1 1 100%; max-width: none; margin-left: 0; } .flt-search { margin-left: 0; } .flt-box input { font-size: 16px; width: 118px; } }
            @media (max-width: 640px) { .legend { display: none; } }
            </style>
            <button class="custom-btn" onclick="savePdf()" id="pdf-btn">📄 PDF 저장</button>
            <button class="custom-btn" onclick="takePic()" id="pic-btn">📸 전체 사진으로 저장</button>
            <div class="flt-search"><label for="flt-q">편명검색</label><div class="flt-box"><input id="flt-q" type="text" placeholder="예) 숫자만" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="10"><button id="flt-x" type="button" title="지우기" aria-label="검색어 지우기">✕</button></div><span id="flt-n"></span></div>
            <div class="side-pick" id="side-pick"><button type="button" data-v="all">전체</button><button type="button" data-v="east">동편</button><button type="button" data-v="west">서편</button></div>
            <div class="legend">
                <div class="legend-cell legend-landing"><span class="legend-plane"><span class="moving"><svg viewBox="0 0 24 24" width="14" height="13" fill="currentColor"><path d="M22,12 c0,1.1 -0.9,2 -2,2 H15 l-4,5 h-2 l2.5,-5 H6 l-2.5,2.5 H2 l1.5,-3.5 C3.2,12.7 3.2,11.3 3.5,11 L2,7.5 h1.5 l2.5,2.5 h5.5 l-2.5,-5 h2 l4,5 h5 c1.1,0 2,0.9 2,2 z" /></svg></span></span>착륙·이동 중</div>
                <div class="legend-cell"><span class="legend-plane"><span><svg viewBox="0 0 24 24" width="14" height="13" fill="currentColor"><path d="M22,12 c0,1.1 -0.9,2 -2,2 H15 l-4,5 h-2 l2.5,-5 H6 l-2.5,2.5 H2 l1.5,-3.5 C3.2,12.7 3.2,11.3 3.5,11 L2,7.5 h1.5 l2.5,2.5 h5.5 l-2.5,-5 h2 l4,5 h5 c1.1,0 2,0.9 2,2 z" /></svg></span></span>게이트 도착</div>
                <div class="legend-cell"><span class="legend-strike">00:00</span>20분 경과</div>
            </div>
            <div id="flt-more"></div>
            <script>
            // 편명검색: 표에 없는 편(지난 편·조회 시간대 밖) 목록. 검색칸 아래 상자에만 보이고 표·합계·저장에는 들어가지 않습니다.
            var FLT_EXTRA = __FLT_EXTRA__;
            var parentWin = window.parent; var parentDoc = parentWin.document;
            // 아이폰·아이패드(사파리)인지 확인합니다. 그 외 기기는 기존 동작 그대로입니다.
            function isIOS() {
                var ua = navigator.userAgent || '';
                return /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
            }
            // 아이폰: 인쇄 화면 대신 표를 그림으로 찍어 A4 여러 장 PDF로 저장합니다(줄 경계에서 나눔). 그 외: 기존 인쇄.
            function savePdf() {
                if (!isIOS()) { window.parent.print(); return; }
                var btn = document.getElementById('pdf-btn'); btn.innerText = "⏳ PDF 만드는 중...";
                var fail = function() { alert("⚠ 오류"); btn.innerText = "📄 PDF 저장"; };
                try {
                    loadLib(parentWin.html2canvas, "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js", function() {
                        loadLib(parentWin.jspdf, "https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js", function() {
                            doCap(parentWin, parentDoc, btn, 'pdf');
                        }, fail);
                    }, fail);
                } catch(e) { btn.innerText = "📄 PDF 저장"; }
            }
            function loadLib(ready, src, done, fail) {
                if (ready) { done(); return; }
                var script = parentDoc.createElement('script'); script.src = src;
                script.onload = done; script.onerror = fail;
                parentDoc.head.appendChild(script);
            }
            function rowCuts(doc, target) {
                var base = target.getBoundingClientRect().top;
                var rows = Array.prototype.map.call(target.querySelectorAll('tr'), function(tr) {
                    var r = tr.getBoundingClientRect(); return [r.top - base, r.bottom - base];
                });
                return rows.map(function(r) { return r[1]; }).filter(function(y) {
                    return !rows.some(function(r) { return r[0] < y - 1 && r[1] > y + 1; });
                });
            }
            function makePdf(win, doc, canvas, cuts, sc) {
                var pdf = new win.jspdf.jsPDF({ orientation: 'p', unit: 'mm', format: 'a4' });
                var mL = 10, mT = 12, cw = 190, ch = 273;
                var pxPerMm = canvas.width / cw, pageH = Math.floor(ch * pxPerMm), y = 0, first = true;
                // 표 마지막 줄 아래 빈 공간만 남는 빈 장이 생기지 않게, 마지막 줄까지만 나눕니다.
                var H = canvas.height;
                if (cuts.length) { H = Math.min(H, Math.round(Math.max.apply(null, cuts) * sc) + Math.round(10 * sc)); }
                while (y < H - 1) {
                    var end = H;
                    if (y + pageH < H) {
                        end = 0;
                        cuts.forEach(function(c) { var b = Math.round(c * sc); if (b > y + 20 && b <= y + pageH && b > end) end = b; });
                        if (!end) end = y + pageH;
                    }
                    var part = doc.createElement('canvas'); part.width = canvas.width; part.height = Math.ceil(end - y);
                    part.getContext('2d').drawImage(canvas, 0, y, canvas.width, part.height, 0, 0, canvas.width, part.height);
                    if (!first) pdf.addPage();
                    pdf.addImage(part.toDataURL('image/jpeg', 0.92), 'JPEG', mL, mT, cw, part.height / pxPerMm);
                    first = false; y = end;
                }
                var url = win.URL.createObjectURL(pdf.output('blob'));
                var link = doc.createElement('a'); link.download = '잡지.pdf'; link.href = url; link.click();
                setTimeout(function() { win.URL.revokeObjectURL(url); }, 60000);
            }
            function takePic() {
                var btn = document.getElementById('pic-btn'); btn.innerText = "⏳ 캡처 중... 잠시만요!";
                try {
                    if (!parentWin.html2canvas) {
                        var script = parentDoc.createElement('script'); script.src = "https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js";
                        script.onload = function() { doCap(parentWin, parentDoc, btn); }; script.onerror = function() { alert("⚠ 오류"); btn.innerText = "📸 캡처"; };
                        parentDoc.head.appendChild(script);
                    } else { doCap(parentWin, parentDoc, btn); }
                } catch(e) { btn.innerText = "📸 캡처"; }
            }
            function doCap(win, doc, btn, mode) {
                var target = doc.querySelector('.block-container') || doc.querySelector('.main');
                var hides = doc.querySelectorAll('[data-testid="stSidebar"], header, iframe, .icon-container');
                var appView = doc.querySelector('.appview-container') || doc.querySelector('[data-testid="stAppViewContainer"]');
                var mainView = doc.querySelector('.main');
                var oldAppOverflow = appView ? appView.style.overflow : ''; var oldAppHeight = appView ? appView.style.height : '';
                var oldMainOverflow = mainView ? mainView.style.overflow : ''; var oldMainHeight = mainView ? mainView.style.height : '';
                if(appView) { appView.style.overflow = 'visible'; appView.style.height = 'auto'; }
                if(mainView) { mainView.style.overflow = 'visible'; mainView.style.height = 'auto'; }
                target.style.paddingTop = '10px'; target.style.marginTop = '0px'; target.style.width = '1100px'; target.style.maxWidth = '1100px';
                hides.forEach(function(e){ e.dataset.old = e.style.display; e.style.display = 'none'; });
                fltPauseUntil = Date.now() + 30000; fltApply(); sideApply();
                setTimeout(function() {
                    // 아이폰은 그림 크기 한도(약 1,600만 화소)를 넘지 않게 배율을 줄입니다. 그 외 기기는 기존 배율(6) 그대로입니다.
                    var sc = 6, cuts = [];
                    if (mode === 'pdf' || isIOS()) {
                        var area = Math.max(1, target.scrollWidth * target.scrollHeight);
                        sc = Math.min(mode === 'pdf' ? 2 : 6, Math.sqrt(16000000 / area));
                    }
                    if (mode === 'pdf') { cuts = rowCuts(doc, target); }
                    win.html2canvas(target, { scale: sc, useCORS: true, backgroundColor: '#ffffff' }).then(function(canvas) {
                        if (mode === 'pdf') { makePdf(win, doc, canvas, cuts, sc); return; }
                        var link = doc.createElement('a'); link.download = '잡지.png'; link.href = canvas.toDataURL('image/png'); link.click();
                    }).catch(function() {
                        if (mode === 'pdf') { alert("⚠ 오류"); }
                    }).finally(function() {
                        if(appView) { appView.style.overflow = oldAppOverflow; appView.style.height = oldAppHeight; }
                        if(mainView) { mainView.style.overflow = oldMainOverflow; mainView.style.height = oldMainHeight; }
                        target.style.paddingTop = ''; target.style.marginTop = ''; target.style.width = ''; target.style.maxWidth = '';
                        hides.forEach(function(e){ e.style.display = e.dataset.old || ''; }); btn.innerText = (mode === 'pdf') ? "📄 PDF 저장" : "📸 전체 사진으로 저장";
                        fltPauseUntil = 0; fltApply(); sideApply();
                    });
                }, 800);
            }
            // 편명검색: 이 브라우저 화면에서만 해당 줄에 빨간 테두리를 칩니다(자료·합계·다른 사람 화면에는 영향 없음).
            // 검색어는 화면이 자동으로 다시 그려져도 남고, 칸을 비우거나 ✕를 누르면 사라집니다.
            var FLT_KEY = 'fltSearchQ', fltPauseUntil = 0, fltTimer = null, fltOrigH = null, fltGrown = false;
            function fltQuery() { var el = document.getElementById('flt-q'); return el ? el.value.replace(/ /g, '').trim().toUpperCase() : ''; }
            function fltApply() {
                var first = null;
                try {
                    var paused = Date.now() < fltPauseUntil, q = fltQuery(), n = 0;
                    Array.prototype.forEach.call(parentDoc.querySelectorAll('table.merged-table tbody tr'), function(tr) {
                        var c = tr.cells && tr.cells[1];
                        var hit = !!(q && c && c.textContent.replace(/ /g, '').trim().toUpperCase().indexOf(q) !== -1);
                        if (hit) { n++; if (!first) first = tr; }
                        var show = hit && !paused;
                        if (tr.classList.contains('flt-hit') !== show) { tr.classList.toggle('flt-hit', show); }
                        // 형광(착륙·이동 중) 줄은 노란색을 그대로 두고 테두리만 칩니다.
                        var keep = show && tr.cells[0].style.backgroundColor === 'rgb(255, 255, 0)';
                        if (tr.classList.contains('flt-keepbg') !== keep) { tr.classList.toggle('flt-keepbg', keep); }
                    });
                    var cnt = document.getElementById('flt-n'), x = document.getElementById('flt-x');
                    if (cnt) { var t = q ? (n + '건') : ''; if (cnt.textContent !== t) cnt.textContent = t; }
                    fltMore(q, paused);
                    if (x) { x.style.display = q ? 'block' : 'none'; }
                } catch(e) {}
                return first;
            }
            function fltMore(q, paused) {
                var box = document.getElementById('flt-more'); if (!box) return;
                var list = (q && !paused) ? FLT_EXTRA.filter(function(r) { return r.f.replace(/ /g, '').toUpperCase().indexOf(q) !== -1; }) : [];
                var key = q + '|' + list.map(function(r) { return r.f + r.g + r.s; }).join(',');
                if (box.dataset.key === key) return;
                box.dataset.key = key; box.textContent = '';
                if (!list.length) { box.style.display = 'none'; document.body.style.flexWrap = ''; return; }
                list.slice(0, 4).forEach(function(r) {
                    var parts = ['🔎 ' + r.f];
                    if (r.t) parts.push(r.t + ' 도착');
                    if (r.o) parts.push(r.o);
                    parts.push(r.c ? r.c : ('게이트 ' + r.g));
                    if (r.p) parts.push(r.p === '확인필요' ? '승객 확인필요' : ('승객 ' + r.p + '명'));
                    var row = document.createElement('div'); row.className = 'flt-more-row';
                    row.appendChild(document.createTextNode(parts.join(' · ') + ' · '));
                    var tag = document.createElement('span'); tag.className = 'flt-more-tag'; tag.textContent = r.s;
                    row.appendChild(tag); box.appendChild(row);
                });
                if (list.length > 4) { var etc = document.createElement('div'); etc.className = 'flt-more-etc'; etc.textContent = '외 ' + (list.length - 4) + '건 · 편명을 더 입력해 주세요'; box.appendChild(etc); }
                document.body.style.flexWrap = 'wrap'; box.style.display = 'block';
            }
            function fltGo() { var f = fltApply(); try { if (f && f.scrollIntoView) f.scrollIntoView({ block: 'center', behavior: 'smooth' }); } catch(e) {} }
            // 좁은 화면에서는 검색 칸·안내가 아랫줄로 내려가므로 이 줄의 높이를 맞춰 줍니다(넓은 화면은 기존 45px 그대로).
            function fltFit() {
                try {
                    var fe = window.frameElement; if (!fe) return;
                    if (fltOrigH === null) fltOrigH = fe.style.height || '';
                    var need = Math.ceil(document.body.getBoundingClientRect().height) + 2;
                    // Streamlit이 이 줄을 감싼 칸(45px 고정)도 같이 늘려야 아래 내용이 밀려 내려갑니다.
                    var box = fe.parentElement;
                    if (need > 50) {
                        var h = need + 'px';
                        if (fe.style.height !== h) fe.style.height = h;
                        if (box && box.style.height !== h) { box.style.height = h; box.style.flexBasis = h; }
                        fltGrown = true;
                    }
                    else if (fltGrown) { fe.style.height = fltOrigH; if (box) { box.style.height = ''; box.style.flexBasis = ''; } fltGrown = false; }
                } catch(e) {}
            }
            (function() {
                var el = document.getElementById('flt-q'), x = document.getElementById('flt-x'); if (!el) return;
                try { el.value = parentWin.sessionStorage.getItem(FLT_KEY) || ''; } catch(e) {}
                var save = function() { try { var v = el.value.trim(); if (v) parentWin.sessionStorage.setItem(FLT_KEY, v); else parentWin.sessionStorage.removeItem(FLT_KEY); } catch(e) {} };
                // 화면이 다시 그려지며 이 줄이 새로 만들어져도, 방금까지 입력 중이었으면 커서를 돌려놓습니다.
                var typing = function() { try { parentWin.sessionStorage.setItem(FLT_KEY + 'At', String(Date.now())); } catch(e) {} };
                try { if (Date.now() - parseInt(parentWin.sessionStorage.getItem(FLT_KEY + 'At') || '0') < 5000) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); } } catch(e) {}
                el.addEventListener('input', function() { save(); typing(); fltApply(); clearTimeout(fltTimer); fltTimer = setTimeout(fltGo, 600); });
                el.addEventListener('keydown', function(ev) { if (ev.key === 'Enter') { clearTimeout(fltTimer); fltGo(); el.blur(); } });
                if (x) x.addEventListener('click', function() { el.value = ''; save(); clearTimeout(fltTimer); fltApply(); el.focus(); });
                fltApply(); fltFit();
                setInterval(function() { fltApply(); fltFit(); }, 700);
                window.addEventListener('resize', fltFit);
            })();
            // 동편만·서편만 크게 보기: 이 브라우저 화면에서만 고른 쪽 표를 넓게·글씨 20px로 보여 줍니다(자료·합계·다른 화면·인쇄·저장에는 영향 없음).
            var SIDE_KEY = 'sidePick';
            function sideMode() { try { var v = parentWin.sessionStorage.getItem(SIDE_KEY); return (v === 'east' || v === 'west') ? v : 'all'; } catch(e) { return 'all'; } }
            function sideApply() {
                try {
                    if (!parentDoc.getElementById('side-pick-style')) {
                        var st = parentDoc.createElement('style'); st.id = 'side-pick-style';
                        st.textContent = '@media screen {'
                            + 'html[data-side="east"] .print-row > .print-col:last-child, html[data-side="west"] .print-row > .print-col:first-child { display: none !important; }'
                            + 'html[data-side="east"] .print-row > .print-col:first-child .merged-table, html[data-side="east"] .print-row > .print-col:first-child .merged-table th, html[data-side="east"] .print-row > .print-col:first-child .merged-table td,'
                            + 'html[data-side="west"] .print-row > .print-col:last-child .merged-table, html[data-side="west"] .print-row > .print-col:last-child .merged-table th, html[data-side="west"] .print-row > .print-col:last-child .merged-table td { font-size: 20px !important; }'
                            + 'html[data-side] .print-row > .print-col h3 { font-size: 20px !important; }'
                            + '}';
                        parentDoc.head.appendChild(st);
                    }
                    var mode = sideMode(), root = parentDoc.documentElement;
                    // 사진·PDF 저장 중에는 양쪽 다 보이게 잠시 풉니다.
                    var want = (mode !== 'all' && Date.now() >= fltPauseUntil) ? mode : '';
                    if ((root.getAttribute('data-side') || '') !== want) { if (want) root.setAttribute('data-side', want); else root.removeAttribute('data-side'); }
                    Array.prototype.forEach.call(document.querySelectorAll('#side-pick button'), function(b) { var on = b.getAttribute('data-v') === mode; if (b.classList.contains('on') !== on) b.classList.toggle('on', on); });
                } catch(e) {}
            }
            (function() {
                Array.prototype.forEach.call(document.querySelectorAll('#side-pick button'), function(b) {
                    b.addEventListener('click', function() { try { var v = b.getAttribute('data-v'); if (v === 'all') parentWin.sessionStorage.removeItem(SIDE_KEY); else parentWin.sessionStorage.setItem(SIDE_KEY, v); } catch(e) {} sideApply(); fltFit(); });
                });
                sideApply(); setInterval(sideApply, 700);
            })();
            function doScrollLogic() {
                var scrollContainer = parentDoc.querySelector('.main') || parentWin;
                var savedScroll = parentWin.sessionStorage.getItem('stScrollPos');
                if (savedScroll && scrollContainer.scrollTo) { scrollContainer.scrollTo(0, parseInt(savedScroll)); }
            }
            setTimeout(doScrollLogic, 100); setTimeout(doScrollLogic, 300); setTimeout(doScrollLogic, 600); setTimeout(doScrollLogic, 1000);
            setInterval(function() {
                var scrollContainer = parentDoc.querySelector('.main') || parentWin;
                var scrollTop = scrollContainer.scrollTop || parentWin.scrollY || 0;
                if(scrollTop > 0) { parentWin.sessionStorage.setItem('stScrollPos', scrollTop); }
            }, 500);
            </script>
            """.replace("__FLT_EXTRA__", flt_extra_json)
            .replace(", .icon-container');", ", .icon-container, .xmas-snow');" if XMAS_MODE else ", .icon-container');")
            .replace('<span class="legend-plane">', '<span class="legend-plane" style="height: 18px; width: 38px;">' if XMAS_MODE else '<span class="legend-plane">')
            .replace('<svg viewBox="0 0 24 24" width="14" height="13" fill="currentColor"><path d="M22,12 c0,1.1 -0.9,2 -2,2 H15 l-4,5 h-2 l2.5,-5 H6 l-2.5,2.5 H2 l1.5,-3.5 C3.2,12.7 3.2,11.3 3.5,11 L2,7.5 h1.5 l2.5,2.5 h5.5 l-2.5,-5 h2 l4,5 h5 c1.1,0 2,0.9 2,2 z" /></svg>', xmas_pair_svg(36, 17) if XMAS_MODE else '<svg viewBox="0 0 24 24" width="14" height="13" fill="currentColor"><path d="M22,12 c0,1.1 -0.9,2 -2,2 H15 l-4,5 h-2 l2.5,-5 H6 l-2.5,2.5 H2 l1.5,-3.5 C3.2,12.7 3.2,11.3 3.5,11 L2,7.5 h1.5 l2.5,2.5 h5.5 l-2.5,-5 h2 l4,5 h5 c1.1,0 2,0.9 2,2 z" /></svg>'), height=45
        )
        
        st.markdown(f"""
            <div class="total-banner" style="position: relative;">
                <div style='margin:0; color:#1E3A8A; font-size: 18px; font-weight: bold;'>📊 총 승객수: {total_p:,}명</div>
                <div style="position: absolute; right: 15px; top: 50%; transform: translateY(-50%); font-weight: bold; color: #1E3A8A; font-size: 16px;">{display_date_str}</div>
            </div>
            <div class="carrier-banner">
                <span class="carrier-item">KE: <span style="color:#1E3A8A;">{ke_s:,}</span>명</span>{oz_item}
                <span class="carrier-item">DL: <span style="color:#1E3A8A;">{dl_s:,}</span>명</span>
            </div>
            <hr style="margin: 2px 0 10px 0; border: 0; border-top: 1px solid #e5e7eb;">
        """, unsafe_allow_html=True)
        
        west_p = final[final['구역'] == '서편']['p_val'].sum()
        east_p = final[final['구역'] == '동편']['p_val'].sum()
        
        w_html = generate_table_html(final[final['구역'] == '서편'], " 서편", west_p, "#DC2626", opt_airline, opt_peak, opt_incoming, base_font_size, target_date, now_kst_time)
        e_html = generate_table_html(final[final['구역'] == '동편'], " 동편", east_p, "#2563EB", opt_airline, opt_peak, opt_incoming, base_font_size, target_date, now_kst_time)
        
        st.markdown(f'<div class="print-row">{e_html}{w_html}</div>', unsafe_allow_html=True)
    if final.empty:
        st.info("선택한 날짜·시간대에 표시할 항공편이 없습니다. 편명 일치 여부와 조회 시간대를 확인해 주세요.")
# 메모리 사용량 기록: 화면에는 표시하지 않고 Streamlit 로그에만 10분마다 한 줄 남깁니다.
# 어떤 오류가 나도 조용히 넘어가므로 홈페이지 동작에는 영향이 없습니다.
MEMORY_LOG_SECONDS = 600
@st.cache_resource(show_spinner=False)
def get_memory_log_state():
    return {"last": None, "lock": threading.Lock()}
def log_memory_usage():
    try:
        state = get_memory_log_state()
        now = time.monotonic()
        with state["lock"]:
            if state["last"] is not None and now - state["last"] < MEMORY_LOG_SECONDS:
                return
            state["last"] = now
        mem = {}
        try:
            with open("/proc/self/status", encoding="utf-8") as status_file:
                for line in status_file:
                    key, _, value = line.partition(":")
                    if key in ("VmRSS", "VmHWM"):
                        mem[key] = int(value.split()[0]) // 1024
        except Exception:
            pass
        sessions = "?"
        try:
            from streamlit.runtime import Runtime
            sessions = Runtime.instance()._session_mgr.num_active_sessions()
        except Exception:
            pass
        print(f"[메모리] {datetime.now(KST):%Y-%m-%d %H:%M:%S} 사용 {mem.get('VmRSS', '?')}MB"
              f" · 최고 {mem.get('VmHWM', '?')}MB · 접속 화면 {sessions}개"
              f" · 작업 {threading.active_count()}개", flush=True)
    except Exception:
        pass
log_memory_usage()
# 표를 그린 뒤에 연결합니다. 서버의 상태 번호가 바뀔 때 화면을 다시 그립니다.
install_shared_screen_updates(gate_hub, api_target_date_str, gate_status["version"])
