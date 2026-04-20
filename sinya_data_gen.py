#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
신야 합성 데이터 생성기 v1.0
빈도 기반 합성 데이터 생성 → ChromaDB 임베딩 학습

사용법:
    python sinya_data_gen.py              # 테스트 1,000개
    python sinya_data_gen.py --full       # 전체 9,800개
    python sinya_data_gen.py --resume     # 이어서 생성
    python sinya_data_gen.py --embed-only # 임베딩만 (생성 건너뜀)
    python sinya_data_gen.py --test       # 분류 정확도 테스트만
"""

import argparse
import json
import os
import random
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# 
# 0. 경로 설정
# 
BASE_DIR     = Path(__file__).parent
DATA_DIR     = BASE_DIR / "training_data"
CHROMA_DIR   = BASE_DIR / "chroma_db"
OUTPUT_JSONL = DATA_DIR / "synthetic_data.jsonl"
CHECKPOINT   = DATA_DIR / "checkpoint.json"
BATCH_SIZE   = 100
EMBED_MODEL  = "jhgan/ko-sroberta-multitask"
COLLECTION   = "sinya_commands"

DATA_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)

# 
# 1. 생성 계획 (빈도 기반)  총 9,800개
# 
# (intent, category, target_count)
PLAN = [
    #  최고빈도 — 이메일 1500개
    ("EMAIL_SUMMARY",       "이메일",   400),
    ("EMAIL_REPLY",         "이메일",   400),
    ("EMAIL_FILTER",        "이메일",   400),
    ("EMAIL_SEARCH",        "이메일",   300),
    #  최고빈도 — 엑셀 1500개
    ("EXCEL_CREATE",        "엑셀",     400),
    ("EXCEL_EDIT",          "엑셀",     400),
    ("EXCEL_ANALYZE",       "엑셀",     350),
    ("EXCEL_CHART",         "엑셀",     350),
    #  고빈도 — 문서 1000개
    ("DOC_WRITE",           "문서",     350),
    ("DOC_SUMMARY",         "문서",     300),
    ("DOC_TRANSLATE",       "문서",     200),
    ("DOC_FORMAT",          "문서",     150),
    #  고빈도 — 일정 1000개
    ("CALENDAR_CHECK",      "일정",     400),
    ("CALENDAR_ADD",        "일정",     350),
    ("CALENDAR_REMIND",     "일정",     250),
    #  고빈도 — 파일 1000개
    ("FILE_FIND",           "파일",     350),
    ("FILE_ORGANIZE",       "파일",     300),
    ("FILE_DELETE",         "파일",     200),
    ("FILE_RENAME",         "파일",     150),
    #  중빈도 — 웹검색 700개
    ("WEB_SEARCH",          "웹검색",   400),
    ("NEWS_SEARCH",         "웹검색",   300),
    #  중빈도 — 앱제어 700개
    ("APP_OPEN",            "앱제어",   300),
    ("APP_CLOSE",           "앱제어",   200),
    ("SYSTEM_CONTROL",      "앱제어",   200),
    #  중빈도 — 자동화 700개
    ("AUTOMATION_REGISTER", "자동화",   700),
    #  저빈도
    ("MUSIC_PLAY",          "음악",     200),
    ("MUSIC_CONTROL",       "음악",     100),
    ("COMPANY_ANALYSIS",    "기업분석", 200),
    ("CHAT",                "일반대화", 200),
]
# 합계: 1500+1500+1000+1000+1000+700+700+700+300+200+200 = 9,800

# 
# 2. 변수 풀
# 
PERSONS = [
    "김대리", "이팀장", "박부장", "최차장", "정과장", "한대리",
    "유팀장", "오부장", "서과장", "강대리", "고팀장", "남차장",
    "홍길동", "이영희", "박철수", "김민지", "장그래", "안영이",
    "클라이언트", "거래처 담당자", "본부장", "사장님", "대표님",
    "마케팅팀", "개발팀", "인사팀", "재무팀", "영업팀", "기획팀",
]
FILES = [
    "보고서.pdf", "데이터.xlsx", "계획서.docx", "견적서.xlsx",
    "회의록.docx", "제안서.pdf", "프레젠테이션.pptx", "계약서.pdf",
    "분기보고서.xlsx", "고객데이터.csv", "예산안.xlsx", "설계서.pdf",
    "이 파일", "첨부 파일", "방금 보낸 파일", "어제 받은 파일",
    "최근 파일", "이번 달 보고서", "Q3 보고서.xlsx",
]
COMPANIES = [
    "삼성전자", "SK하이닉스", "LG전자", "현대차", "카카오",
    "네이버", "쿠팡", "배달의민족", "토스", "크래프톤",
    "셀트리온", "삼성바이오로직스", "포스코", "한화에어로스페이스",
    "애플", "테슬라", "엔비디아", "마이크로소프트", "구글", "아마존",
    "메타", "TSMC", "ASML", "삼성SDI", "LG에너지솔루션",
]
APPS = [
    "엑셀", "워드", "파워포인트", "크롬", "카카오톡", "슬랙",
    "노션", "줌", "팀즈", "아웃룩", "파이어폭스", "엣지",
    "포토샵", "VS코드", "메모장", "계산기", "탐색기", "설정",
]
MUSIC = [
    "Pretender", "LOVE DIVE", "Dynamite", "봄날", "DNA",
    "고백", "사랑인가봐", "라일락", "Celebrity", "After LIKE",
    "클래식", "재즈", "힙합", "팝송", "발라드", "K팝",
    "BTS 노래", "아이유 노래", "에스파 노래", "NewJeans 노래",
    "운동할 때 듣는 음악", "집중할 수 있는 음악", "잔잔한 음악",
    "로파이", "뉴에이지", "인디음악", "OST",
]
TIMES = [
    "오늘", "내일", "모레", "이번 주", "다음 주", "이번 달",
    "오전", "오후", "저녁", "아침", "점심",
    "9시", "10시", "2시", "3시 30분", "오후 2시", "오전 10시",
    "월요일", "화요일", "수요일", "목요일", "금요일", "주말",
]
QUERIES = [
    "파이썬 튜토리얼", "맛집 추천", "날씨 예보", "최신 뉴스",
    "주식 시세", "환율", "AI 관련 기사", "스포츠 결과",
    "영화 정보", "여행 정보", "요리 레시피", "건강 정보",
    "기술 트렌드", "경제 뉴스", "부동산 정보", "파이썬 강의",
]
TOPICS = [
    "AI 트렌드", "반도체 산업", "전기차 시장", "클라우드 서비스",
    "K팝 소식", "국내 경제", "미국 증시", "금리 동향",
    "IT 뉴스", "부동산 동향", "스포츠 뉴스", "날씨",
]
FOLDERS = [
    "Downloads", "Documents", "바탕화면", "사진 폴더",
    "작업 폴더", "프로젝트 폴더", "보고서 폴더", "데이터 폴더",
]
AUTO_INTERVALS = ["매일", "매주", "매달", "매시간", "30분마다", "1시간마다"]
AUTO_TIMES     = ["9시", "오전 9시", "오후 2시", "저녁 8시", "출근 전"]
AUTO_TASKS     = [
    "브리핑", "보고서 작성", "백업", "이메일 확인", "뉴스 요약",
    "일정 확인", "메일 정리", "데이터 수집", "파일 정리",
    "주식 시세 확인", "날씨 알림", "할 일 정리",
]

# 
# 3. 말투 스타일
# 
SUFFIXES = {
    "반말":   ["해줘", "해", "줘", "해봐", "해줄래", "해줘!",
               "해봐줘", "해줘 좀", "처리해줘", "해줘요"],
    "존댓말": ["해주세요", "해주실 수 있나요", "부탁드립니다",
               "해주시겠어요", "해주실 수 있을까요",
               "처리해주세요", "확인해주세요", "정리해주세요"],
    "중립":   ["해줄 수 있어", "해줄래요", "해줘?",
               "가능해", "할 수 있어?", "해줘요"],
}
PREFIXES = ["", "", "", "", "좀 ", "잠깐 ", "빨리 ",
            "지금 ", "바로 ", "자세하게 ", "간단히 "]

# 
# 4. 인텐트별 템플릿
# 
TEMPLATES: Dict[str, List[str]] = {

# -- 이메일 --------------------------------------------------
"EMAIL_SUMMARY": [
    "이메일 요약",
    "받은 메일 요약",
    "오늘 받은 이메일 요약",
    "이메일 정리",
    "받은 메일 정리",
    "미읽 메일 요약",
    "안 읽은 이메일 요약",
    "오늘 메일 정리",
    "메일함 정리",
    "새 메일 요약",
    "이메일 내용 정리",
    "이번 주 받은 메일 정리",
    "읽지 않은 메일 전부 요약",
    "수신함 정리",
    "이메일 브리핑",
    "메일 내용 간단히 요약",
    "오늘 온 이메일 중요한 것만 요약",
    "받은 메일 중 중요한 거 골라서 정리",
    "메일 요약",
    "오늘 수신 메일 요약",
    "메일 전체 정리",
    "중요 메일 브리핑",
],

"EMAIL_REPLY": [
    "{person}한테 답장",
    "{person}에게 답장 작성",
    "{person}한테 메일 답장 초안",
    "이 메일에 답장",
    "수신 메일에 답장 초안 작성",
    "{person}에게 회신",
    "이 이메일에 대한 답변",
    "{person}한테 메일 보내줘",
    "{person}에게 메일 작성",
    "답장 이메일 초안",
    "메일 회신",
    "{person}한테 메일 쓰기",
    "이메일 답변 초안",
    "답장 써줘",
    "{person}한테 정중하게 답장",
    "거절 메일 써줘",
    "감사 메일 작성",
    "사과 메일 써줘",
    "{person}한테 미팅 요청 메일",
    "영어로 답장",
],

"EMAIL_FILTER": [
    "중요 메일만 골라줘",
    "스팸 정리",
    "스팸 메일 삭제",
    "광고 메일 정리",
    "안 읽은 메일 분류",
    "이메일 분류",
    "메일 필터링",
    "중요도별로 메일 정리",
    "스팸 필터 적용",
    "불필요한 메일 삭제",
    "구독 메일 정리",
    "발신자별로 메일 분류",
    "날짜별로 메일 정리",
    "프로모션 메일 삭제",
    "안 읽은 메일만 보여줘",
    "중요 메일 따로 저장",
    "메일 카테고리 분류",
    "뉴스레터 정리",
    "오래된 메일 삭제",
],

"EMAIL_SEARCH": [
    "{person}한테서 온 메일 찾아줘",
    "{person} 메일 검색",
    "지난 주 메일 찾기",
    "첨부파일 있는 메일 찾아줘",
    "계약서 관련 메일 검색",
    "이메일 검색",
    "{person}이 보낸 메일",
    "특정 날짜 메일 검색",
    "키워드로 메일 검색",
    "첨부파일 메일 검색",
    "중요 메일 찾기",
    "미읽 메일 검색",
    "오늘 받은 메일 중에서 {person} 거",
    "가장 최근 {person} 메일",
    "보고서 관련 메일 찾기",
],

# -- 엑셀 --------------------------------------------------
"EXCEL_CREATE": [
    "{file} 엑셀로 만들어줘",
    "엑셀 파일 새로 만들어줘",
    "이 데이터 엑셀로 정리",
    "표 만들어줘",
    "엑셀 시트 만들어줘",
    "데이터 엑셀 파일 생성",
    "새 엑셀 만들기",
    "이 내용 엑셀로 작성",
    "스프레드시트 만들어줘",
    "엑셀 문서 만들어줘",
    "구글 시트 만들어줘",
    "데이터 표로 정리",
    "엑셀 작성",
    "새 워크시트 만들어줘",
    "이 데이터 표 형식으로 만들어줘",
    "엑셀 파일로 저장",
    "데이터 정리해서 엑셀로",
    "엑셀 새 파일",
    "CSV 엑셀로 변환",
],

"EXCEL_EDIT": [
    "피벗테이블 만들어줘",
    "중복 제거",
    "필터 걸어줘",
    "특정 열 삭제",
    "행 추가해줘",
    "열 추가",
    "데이터 수정",
    "셀 합치기",
    "데이터 정렬",
    "조건부 서식 적용",
    "피벗 테이블 수정",
    "열 숨기기",
    "시트 추가",
    "시트 이름 바꾸기",
    "VLOOKUP 넣어줘",
    "엑셀 수식 넣어줘",
    "자동 필터 적용",
    "텍스트 나누기",
    "데이터 유효성 검사",
    "조건부 서식 추가",
    "함수 넣어줘",
    "IF 함수 적용",
],

"EXCEL_ANALYZE": [
    "이 표 합계 구해줘",
    "평균 계산해줘",
    "데이터 분석해줘",
    "통계 내줘",
    "최댓값 최솟값 찾아줘",
    "데이터 요약 통계",
    "이 데이터 패턴 분석",
    "매출 분석해줘",
    "데이터 트렌드 분석",
    "비교 분석해줘",
    "이상치 찾아줘",
    "데이터 분포 확인",
    "합계 평균 구해줘",
    "{file} 분석해줘",
    "월별 집계해줘",
    "분기별 합산",
    "데이터 리포트",
    "숫자 분석해줘",
],

"EXCEL_CHART": [
    "그래프 만들어줘",
    "차트 만들어줘",
    "막대그래프 만들어줘",
    "꺾은선 그래프",
    "파이차트 만들어줘",
    "데이터 시각화",
    "그래프로 보여줘",
    "차트로 표현해줘",
    "비교 그래프 만들어줘",
    "추세선 그래프",
    "원형 그래프 만들어줘",
    "데이터 차트로 시각화",
    "막대 차트 그려줘",
    "꺾은선 차트",
    "분산형 차트",
    "이 데이터 그래프로 만들어줘",
    "영역형 차트",
],

# -- 문서 --------------------------------------------------
"DOC_WRITE": [
    "보고서 써줘",
    "보고서 초안 작성",
    "기획서 써줘",
    "제안서 작성",
    "회의록 정리",
    "문서 작성",
    "공문 써줘",
    "소개서 작성",
    "계획서 써줘",
    "PPT 내용 써줘",
    "문서 초안",
    "업무 보고서 작성",
    "프로젝트 계획서 써줘",
    "견적서 작성",
    "이메일 형식으로 작성",
    "프레젠테이션 내용 작성",
    "보고서 템플릿",
    "직무기술서 작성",
    "품의서 써줘",
    "업무일지 써줘",
],

"DOC_SUMMARY": [
    "이거 요약해줘",
    "{file} 요약",
    "문서 요약",
    "내용 정리해줘",
    "핵심만 뽑아줘",
    "요점 정리",
    "이 문서 핵심 요약",
    "보고서 요약해줘",
    "글 요약",
    "주요 내용 정리",
    "이 내용 간단히 요약",
    "요약본 만들어줘",
    "핵심 내용 추출",
    "3줄 요약해줘",
    "간단히 정리해줘",
    "중요 내용만 뽑아줘",
    "한 줄 요약",
    "요약 정리",
    "이 글 핵심이 뭐야",
],

"DOC_TRANSLATE": [
    "번역해줘",
    "영어로 번역",
    "한국어로 번역",
    "일본어로 번역",
    "중국어로 번역",
    "이 문서 영어로",
    "영문 번역",
    "한영 번역",
    "영한 번역",
    "이 문장 번역",
    "전문 번역",
    "이 내용 영어로 바꿔줘",
    "한국어로 바꿔줘",
    "원문 번역",
    "자연스럽게 번역",
],

"DOC_FORMAT": [
    "이메일 형식으로 바꿔줘",
    "PPT로 만들어줘",
    "PDF로 변환",
    "마크다운으로 변환",
    "Word 파일로 바꾸기",
    "보고서 형식으로 바꿔줘",
    "표 형식으로 정리",
    "구조화해줘",
    "목차 추가해줘",
    "헤딩 추가",
    "형식 맞춰줘",
    "글 형식 정리",
],

# -- 일정 --------------------------------------------------
"CALENDAR_CHECK": [
    "내일 일정 알려줘",
    "{time} 일정 확인",
    "오늘 스케줄",
    "이번 주 일정",
    "다음 주 일정 알려줘",
    "이번 달 일정",
    "{person} 일정 확인",
    "오늘 뭐 있어",
    "내일 뭐야",
    "일정 확인",
    "스케줄 확인해줘",
    "이번 주 일정 정리",
    "미팅 언제야",
    "약속 언제 있어",
    "오늘 미팅 몇 시야",
    "다음 미팅 확인",
    "{time} 스케줄 알려줘",
    "회의 일정 확인",
    "오늘 비어있는 시간",
    "{time} 빈 슬롯 확인",
],

"CALENDAR_ADD": [
    "미팅 잡아줘",
    "{time}에 일정 추가",
    "회의 예약",
    "약속 추가해줘",
    "{person}랑 미팅 잡아줘",
    "일정 등록",
    "캘린더에 추가",
    "스케줄 추가",
    "{time}에 {person} 미팅",
    "회의 일정 추가",
    "약속 잡기",
    "일정 만들어줘",
    "미팅 예약해줘",
    "스케줄 등록해줘",
    "{time}에 회의 잡아줘",
    "일정 추가해줘",
    "내일 오전에 미팅 잡아줘",
    "구글 캘린더에 추가",
],

"CALENDAR_REMIND": [
    "알람 설정해줘",
    "{time}에 알림",
    "리마인더 만들어줘",
    "알람 맞춰줘",
    "잊지 않게 알려줘",
    "{time}에 알람",
    "알림 설정",
    "알람 등록",
    "리마인드해줘",
    "{time} 알림 설정",
    "타이머 맞춰줘",
    "알람 추가",
    "중요한 거 알려줘",
    "{time}에 깨워줘",
    "내일 아침에 알려줘",
],

# -- 파일 --------------------------------------------------
"FILE_FIND": [
    "{file} 찾아줘",
    "파일 검색",
    "{folder}에서 파일 찾기",
    "최근 파일 찾아줘",
    "파일 위치 알려줘",
    "어제 저장한 파일 찾기",
    "보고서 파일 찾아줘",
    "PDF 파일 찾기",
    "엑셀 파일 찾아줘",
    "특정 파일 검색",
    "파일 어디 있어",
    "{file} 어디 저장했어",
    "최근 수정 파일",
    "큰 파일 찾아줘",
    "이름 모르는 파일 찾기",
    "오래된 파일 찾기",
    "사진 찾아줘",
],

"FILE_ORGANIZE": [
    "폴더 정리해줘",
    "바탕화면 정리",
    "파일 정리",
    "다운로드 폴더 정리",
    "파일 분류해줘",
    "파일 이동시켜줘",
    "폴더 구조 정리",
    "날짜별로 파일 정리",
    "종류별로 정리",
    "{folder} 정리해줘",
    "파일 모아줘",
    "중복 파일 정리",
    "파일 백업",
    "오래된 파일 정리",
    "분산된 파일 한 곳에",
    "파일 자동 분류",
],

"FILE_DELETE": [
    "중복 파일 삭제",
    "오래된 파일 삭제",
    "{file} 삭제해줘",
    "불필요한 파일 삭제",
    "임시 파일 삭제",
    "큰 파일 삭제",
    "오류 파일 삭제",
    "백업 파일 삭제",
    "중복 제거",
    "쓸모없는 파일 삭제",
    "파일 삭제",
    "공간 확보해줘",
    "캐시 파일 삭제",
],

"FILE_RENAME": [
    "파일 이름 바꿔줘",
    "{file} 이름 변경",
    "파일명 수정",
    "이름 통일시켜줘",
    "파일 이름 정리",
    "번호 붙여서 이름 바꾸기",
    "날짜 넣어서 이름 변경",
    "파일 이름 규칙 맞추기",
    "이름 바꾸기",
    "파일명 변경",
    "일괄 이름 변경",
    "파일명 일괄 수정",
],

# -- 웹검색 --------------------------------------------------
"WEB_SEARCH": [
    "크롬으로 {query} 검색해줘",
    "크롬에서 {query} 검색",
    "크롬으로 {query} 찾아줘",
    "구글에서 {query} 찾아줘",
    "구글로 {query} 검색해줘",
    "{query} 검색해줘",
    "인터넷에서 {query} 찾기",
    "네이버로 {query} 검색",
    "네이버에서 {query} 찾아줘",
    "{query} 찾아봐줘",
    "웹에서 {query} 검색",
    "{query} 정보 찾아줘",
    "{query} 알아봐줘",
    "{query} 인터넷 검색",
    "{query} 구글링해줘",
    "{query} 좀 찾아줘",
    "빙으로 {query} 검색",
    "{query} 관련 정보 찾아줘",
    "유튜브에서 {query} 검색해줘",
    "다음에서 {query} 검색",
    "{query} 검색 결과 보여줘",
    "크롬 켜서 {query} 검색해줘",
    "크롬 열어서 {query} 검색",
],

"NEWS_SEARCH": [
    "오늘 뉴스 알려줘",
    "{topic} 최신 뉴스",
    "최신 뉴스 요약",
    "오늘 주요 뉴스",
    "{topic} 관련 뉴스 검색",
    "뉴스 알려줘",
    "오늘 이슈 뭐야",
    "최신 소식 알려줘",
    "{topic} 뉴스 찾아줘",
    "경제 뉴스 알려줘",
    "IT 뉴스 요약",
    "오늘의 뉴스 브리핑",
    "주요 뉴스 정리",
    "{topic} 동향 알려줘",
    "실시간 뉴스",
    "속보 알려줘",
],

# -- 앱제어 --------------------------------------------------
"APP_OPEN": [
    "{app} 켜줘",
    "{app} 열어줘",
    "{app} 실행해줘",
    "{app} 시작해줘",
    "{app} 열어",
    "{app} 켜",
    "{app} 실행",
    "{app} 띄워줘",
    "{app} 올려줘",
    "{app} 실행시켜줘",
    "{app} 좀 켜줘",
    "{app} 열어볼게",
    "{app} 실행해",
    "{app} 틀어줘",
],

"APP_CLOSE": [
    "{app} 꺼줘",
    "{app} 닫아줘",
    "{app} 종료해줘",
    "{app} 끄기",
    "{app} 닫기",
    "{app} 종료",
    "{app} 닫아",
    "{app} 꺼",
    "모든 앱 닫아줘",
    "백그라운드 앱 종료",
    "열려있는 앱 전부 닫아줘",
    "{app} 다 꺼줘",
    "실행 중인 {app} 닫기",
],

"SYSTEM_CONTROL": [
    "볼륨 올려줘",
    "볼륨 낮춰줘",
    "음소거",
    "볼륨 높여줘",
    "소리 키워줘",
    "소리 낮춰줘",
    "화면 캡처해줘",
    "스크린샷 찍어줘",
    "밝기 올려줘",
    "밝기 낮춰줘",
    "볼륨 올려",
    "볼륨 내려",
    "뮤트",
    "화면 녹화해줘",
    "다크모드 켜줘",
    "절전모드",
    "소리 키워",
    "소리 줄여",
    "볼륨 조절",
    "화면 밝기 조절",
],

# -- 자동화 --------------------------------------------------
"AUTOMATION_REGISTER": [
    "{interval} {auto_time}에 {task}",
    "{interval} {task} 자동으로 해줘",
    "{task} 자동화해줘",
    "{interval}마다 {task}",
    "자동으로 {task}",
    "{task} 예약해줘",
    "{interval} {task} 실행",
    "{task} 스케줄 등록",
    "{task} 자동 실행 설정",
    "{interval} {task} 하게 해줘",
    "자동화 설정: {task}",
    "{task} 반복 실행 등록",
    "{interval} {auto_time} {task} 스케줄",
    "매일 아침 {task} 자동으로",
    "{task} 주기적으로 실행",
    "자동 {task} 설정",
    "{interval}마다 {task} 해줘",
    "매일 {auto_time}에 자동으로 {task}",
    "{task} 스케줄링",
    "{interval} {auto_time} {task} 자동화",
    "주기적으로 {task} 해줘",
    "타이머로 {task} 설정",
],

# -- 음악 --------------------------------------------------
"MUSIC_PLAY": [
    "{music} 틀어줘",
    "{music} 재생해줘",
    "{music} 들려줘",
    "{music} 플레이해줘",
    "{music} 틀어",
    "{music} 재생",
    "{music} 켜줘",
    "음악 틀어줘",
    "노래 틀어줘",
    "{music} 들을래",
    "{music} 재생시켜줘",
    "음악 재생",
    "{music} 재생해",
    "{music} 들어볼래",
    "지금 {music} 틀어줘",
    "{music} 좀 틀어줘",
    "{music} 켜줘",
    "노래 {music}",
],

"MUSIC_CONTROL": [
    "다음 곡",
    "이전 곡",
    "일시정지",
    "다시 재생",
    "다음 곡 틀어줘",
    "이전 곡으로",
    "멈춰줘",
    "정지해줘",
    "계속 재생",
    "셔플",
    "반복 재생",
    "다음",
    "이전",
    "일시정지해줘",
    "멈춰",
],

# -- 기업분석 --------------------------------------------------
"COMPANY_ANALYSIS": [
    "{company} 분석해줘",
    "{company} 기업 분석",
    "{company} 투자 분석",
    "{company} 재무 분석",
    "{company} 리포트 써줘",
    "{company} 어때",
    "{company} 주식 분석",
    "{company} 전망",
    "{company} SWOT 분석",
    "{company} 사업 분석",
    "{company} 경쟁력 분석",
    "{company} 뉴스 정리",
    "{company} 실적 분석",
    "{company} 기업가치 분석",
    "{company} 투자 의견",
    "{company} 산업 분석",
    "{company} 주가 분석",
    "{company} 배당 분석",
],

# -- 일반대화 --------------------------------------------------
"CHAT": [
    "안녕",
    "안녕하세요",
    "잘 지내",
    "뭐하고 있어",
    "심심해",
    "오늘 날씨 어때",
    "점심 뭐 먹을까",
    "피곤해",
    "잠깐 얘기해",
    "고마워",
    "수고했어",
    "잘 부탁해",
    "도움이 필요해",
    "신야야",
    "잘 자",
    "좋은 아침",
    "오늘 어땠어",
    "뭐가 좋아",
    "추천해줘",
    "질문 있어",
    "그거 설명해줘",
    "모르겠어",
    "어떻게 생각해",
],
}  # end TEMPLATES

# 
# 5. 생성 로직
# 
_VARS = {
    "{person}":        lambda: random.choice(PERSONS),
    "{file}":          lambda: random.choice(FILES),
    "{company}":       lambda: random.choice(COMPANIES),
    "{app}":           lambda: random.choice(APPS),
    "{music}":         lambda: random.choice(MUSIC),
    "{time}":          lambda: random.choice(TIMES),
    "{query}":         lambda: random.choice(QUERIES),
    "{topic}":         lambda: random.choice(TOPICS),
    "{folder}":        lambda: random.choice(FOLDERS),
    "{interval}":      lambda: random.choice(AUTO_INTERVALS),
    "{auto_time}":     lambda: random.choice(AUTO_TIMES),
    "{task}":          lambda: random.choice(AUTO_TASKS),
}

def _fill(tpl: str) -> str:
    for var, fn in _VARS.items():
        while var in tpl:
            tpl = tpl.replace(var, fn(), 1)
    return tpl

def _pick_style() -> str:
    r = random.random()
    if r < 0.40: return "반말"
    if r < 0.80: return "존댓말"
    return "중립"

def _pick_clarity() -> str:
    r = random.random()
    if r < 0.40: return "명확"
    if r < 0.70: return "애매"
    if r < 0.90: return "긴설명"
    return "오타"

_TYPO_MAP = {
    "이메일": ["이메ㅣㄹ", "이멜", "이-메일"],
    "엑셀":   ["액셀", "엑슬"],
    "파일":   ["피일", "파일"],
    "요약":   ["요역", "요얍"],
    "정리":   ["정릐", "정리ㅣ"],
    "찾아줘": ["차자줘", "찾아줘요"],
    "해주세요": ["해주세여", "해요"],
}

def _add_typo(text: str) -> str:
    for correct, variants in _TYPO_MAP.items():
        if correct in text:
            return text.replace(correct, random.choice(variants), 1)
    # 마지막 글자 탈락
    if len(text) > 3:
        idx = random.randint(len(text)//2, len(text)-1)
        return text[:idx] + text[idx+1:]
    return text

def _build_sample(intent: str) -> dict:
    templates = TEMPLATES.get(intent, [""])
    tpl   = random.choice(templates)
    text  = _fill(tpl)
    style = _pick_style()
    clarity = _pick_clarity()

    if clarity == "오타":
        text = _add_typo(text)
    elif clarity == "긴설명":
        suffix = random.choice(SUFFIXES[style])
        intros  = ["오늘", "방금", "좀 전에", "지금"]
        conj    = ["인데", "있는데", "하고 싶은데"]
        text = f"{random.choice(intros)} {text} {random.choice(conj)} {suffix}"
    elif clarity == "애매":
        vague = ["좀", "이거", "해줘", "봐줘", "있어"]
        text = text + " " + random.choice(vague)
    else:  # 명확
        prefix = random.choice(PREFIXES)
        suffix = random.choice(SUFFIXES[style])
        text = prefix + text + " " + suffix

    return {
        "id":      str(uuid.uuid4()),
        "text":    text.strip(),
        "intent":  intent,
        "style":   style,
        "clarity": clarity,
        "created": datetime.now().isoformat(),
    }

def generate_batch(intent: str, count: int) -> List[dict]:
    seen: set = set()
    out:  List[dict] = []
    for _ in range(count * 6):
        if len(out) >= count:
            break
        s = _build_sample(intent)
        key = s["text"].strip().lower()
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out

# 
# 6. 체크포인트
# 
def load_existing_counts() -> Dict[str, int]:
    counts: Dict[str, int] = {}
    if not OUTPUT_JSONL.exists():
        return counts
    with open(OUTPUT_JSONL, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                k = rec.get("intent", "")
                counts[k] = counts.get(k, 0) + 1
            except Exception:
                pass
    return counts

def save_checkpoint(counts: Dict[str, int]):
    with open(CHECKPOINT, "w", encoding="utf-8") as f:
        json.dump(counts, f, ensure_ascii=False, indent=2)

# 
# 7. 임베딩 + ChromaDB 저장
# 
def embed_and_store(silent: bool = False):
    def log(msg):
        if not silent:
            print(msg)

    log(f"\n{'-'*55}")
    log(f"  [임베딩] sentence-transformers 모델 로드 중...")
    log(f"  모델: {EMBED_MODEL}")

    try:
        from sentence_transformers import SentenceTransformer
        import chromadb
    except ImportError:
        log("[오류] 패키지 미설치. 실행:")
        log("  pip install sentence-transformers chromadb")
        return

    model = SentenceTransformer(EMBED_MODEL)
    log("[임베딩] 모델 로드 완료")

    # 데이터 로드
    records: List[dict] = []
    with open(OUTPUT_JSONL, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    records.append(json.loads(line))
                except Exception:
                    pass
    log(f"[임베딩] {len(records):,}개 로드")

    # ChromaDB 연결 (영구 저장)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(
        COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )

    # 배치 임베딩
    EMBED_BATCH = 256
    total = len(records)
    t0 = time.time()

    for i in range(0, total, EMBED_BATCH):
        batch = records[i : i + EMBED_BATCH]
        texts = [r["text"] for r in batch]
        embeddings = model.encode(texts, show_progress_bar=False).tolist()

        collection.add(
            ids=[r["id"] for r in batch],
            embeddings=embeddings,
            documents=texts,
            metadatas=[
                {
                    "intent":  r["intent"],
                    "style":   r.get("style", ""),
                    "clarity": r.get("clarity", ""),
                }
                for r in batch
            ],
        )

        done = min(i + EMBED_BATCH, total)
        pct  = done / total * 100
        eta  = (time.time() - t0) / done * (total - done) if done > 0 else 0
        print(
            f"\r  [{_bar(done, total)}] {done:,}/{total:,} ({pct:.1f}%) ETA:{eta:.0f}s",
            end="",
            flush=True,
        )

    elapsed = time.time() - t0
    log(f"\n[임베딩] 완료! {total:,}개 → ChromaDB  ({elapsed:.1f}초)")
    log(f"  저장 경로: {CHROMA_DIR}")

    # 정확도 테스트
    _run_accuracy_test(collection, model)


def _bar(done: int, total: int, width: int = 28) -> str:
    filled = int(width * done / total)
    return "#" * filled + "." * (width - filled)


def _run_accuracy_test(collection, model):
    TEST_CASES = [
        ("이메일 요약해줘",        "EMAIL_SUMMARY"),
        ("받은 메일 정리",         "EMAIL_SUMMARY"),
        ("엑셀로 만들어줘",        "EXCEL_CREATE"),
        ("피벗테이블 만들어줘",    "EXCEL_EDIT"),
        ("보고서 써줘",            "DOC_WRITE"),
        ("내일 일정 알려줘",       "CALENDAR_CHECK"),
        ("파일 찾아줘",            "FILE_FIND"),
        ("파이썬 튜토리얼 검색해줘", "WEB_SEARCH"),
        ("Pretender 틀어줘",       "MUSIC_PLAY"),
        ("볼륨 올려줘",            "SYSTEM_CONTROL"),
        ("매일 9시에 브리핑 해줘", "AUTOMATION_REGISTER"),
        ("삼성전자 분석해줘",      "COMPANY_ANALYSIS"),
        ("안녕",                   "CHAT"),
    ]

    print(f"\n{'-'*55}")
    print("  [테스트] 분류 정확도 확인")
    print(f"{'-'*55}")

    correct = 0
    for text, expected in TEST_CASES:
        emb    = model.encode([text]).tolist()
        result = collection.query(query_embeddings=emb, n_results=1)
        if result["metadatas"] and result["metadatas"][0]:
            predicted = result["metadatas"][0][0]["intent"]
            ok = "" if predicted == expected else ""
            if predicted == expected:
                correct += 1
            print(f"  {ok} \"{text}\"")
            if predicted != expected:
                print(f"       → {predicted} (기대: {expected})")
        else:
            print(f"   \"{text}\" → 결과 없음")

    accuracy = correct / len(TEST_CASES) * 100
    print(f"{'-'*55}")
    print(f"  정확도: {correct}/{len(TEST_CASES)} ({accuracy:.1f}%)")
    if accuracy < 90:
        print("  ️  목표 95% 미달 — 데이터를 더 생성하거나 모델을 파인튜닝하세요")
    else:
        print("   목표 달성!")


# 
# 8. 생성 메인
# 
def run_generate(target_total: int, resume: bool):
    FULL_TOTAL = 9800
    scale = target_total / FULL_TOTAL

    plan = [
        (intent, cat, max(1, round(cnt * scale)))
        for intent, cat, cnt in PLAN
    ]
    actual_total = sum(c for _, _, c in plan)

    print(f"\n{'='*55}")
    print(f"  신야 합성 데이터 생성기 v1.0")
    print(f"  목표: {target_total:,}개  (실제: {actual_total:,}개)")
    print(f"  배치: {BATCH_SIZE}개씩 | 출력: {OUTPUT_JSONL.name}")
    print(f"{'='*55}")

    # 기존 데이터 파악
    existing = load_existing_counts()
    existing_total = sum(existing.values())

    if existing_total > 0 and not resume:
        try:
            resp = input(f"\n기존 데이터 {existing_total:,}개 발견. 이어서 생성하시겠습니까? [y/N]: ")
        except (EOFError, KeyboardInterrupt):
            resp = "y"
        if resp.lower() == "y":
            resume = True
        else:
            if OUTPUT_JSONL.exists():
                OUTPUT_JSONL.unlink()
            if CHECKPOINT.exists():
                CHECKPOINT.unlink()
            existing = {}
            existing_total = 0
            print("기존 데이터 초기화.")

    t_start = time.time()

    with open(OUTPUT_JSONL, "a", encoding="utf-8") as outf:
        for idx, (intent, category, target_count) in enumerate(plan, 1):
            already = existing.get(intent, 0)
            need    = target_count - already

            prefix = f"[{idx:02d}/{len(plan)}] {intent:<25s}"

            if need <= 0:
                print(f"{prefix} 완료 ({already}/{target_count})")
                continue

            print(f"\n{prefix} 목표:{target_count}  기존:{already}  필요:{need}")

            generated  = 0
            retry_cnt  = 0

            while generated < need:
                batch_size = min(BATCH_SIZE, need - generated)
                try:
                    batch = generate_batch(intent, batch_size)
                    for rec in batch:
                        outf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    outf.flush()

                    generated += len(batch)
                    existing[intent] = already + generated
                    save_checkpoint(existing)

                    total_done = sum(existing.values())
                    pct_global = total_done / actual_total * 100
                    elapsed    = time.time() - t_start
                    eta = (elapsed / total_done * (actual_total - total_done)
                           if total_done > 0 else 0)

                    print(
                        f"  [{_bar(generated, need)}] {generated}/{need}"
                        f" | 전체 {pct_global:.1f}% | ETA:{eta:.0f}s",
                        end="\r",
                    )
                    retry_cnt = 0

                except KeyboardInterrupt:
                    print("\n\n중단됨. 재시작하려면 --resume 옵션을 사용하세요.")
                    sys.exit(0)
                except Exception as exc:
                    retry_cnt += 1
                    if retry_cnt >= 3:
                        print(f"\n  ️  {intent} 3회 실패, 건너뜀: {exc}")
                        break
                    print(f"\n  재시도 {retry_cnt}/3: {exc}")
                    time.sleep(1)

            print(f"   {intent}: {already + generated}/{target_count}")

    final_counts = load_existing_counts()
    final_total  = sum(final_counts.values())
    elapsed      = time.time() - t_start

    print(f"\n{'='*55}")
    print(f"  생성 완료!  총 {final_total:,}개  ({elapsed:.1f}초)")

    # 인텐트별 통계
    print(f"\n  {'인텐트':<28s} {'생성':>6s} / {'목표':>6s}")
    print(f"  {'-'*44}")
    for intent, cat, tgt in plan:
        got = final_counts.get(intent, 0)
        bar = "" if got >= tgt else "️ "
        print(f"  {bar} {intent:<26s} {got:>6,} / {tgt:>6,}")
    print(f"{'='*55}")


# 
# 9. 엔트리포인트
# 
def main():
    parser = argparse.ArgumentParser(description="신야 합성 데이터 생성기")
    parser.add_argument(
        "--target", type=int, default=1000,
        help="생성 목표 수량 (기본: 1,000 테스트)",
    )
    parser.add_argument(
        "--full", action="store_true",
        help="전체 9,800개 생성",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="기존 데이터 이어서 생성",
    )
    parser.add_argument(
        "--embed-only", action="store_true",
        help="데이터 생성 건너뛰고 임베딩만 실행",
    )
    parser.add_argument(
        "--test", action="store_true",
        help="분류 정확도 테스트만 실행",
    )
    args = parser.parse_args()

    # -- 임베딩 전용
    if args.embed_only:
        if not OUTPUT_JSONL.exists():
            print("[오류] 데이터 파일 없음. 먼저 생성하세요.")
            sys.exit(1)
        embed_and_store()
        return

    # -- 테스트 전용
    if args.test:
        try:
            from sentence_transformers import SentenceTransformer
            import chromadb
        except ImportError:
            print("[오류] pip install sentence-transformers chromadb")
            sys.exit(1)
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        try:
            col = client.get_collection(COLLECTION)
        except Exception:
            print("[오류] ChromaDB 컬렉션 없음. 먼저 임베딩을 실행하세요.")
            sys.exit(1)
        model = SentenceTransformer(EMBED_MODEL)
        _run_accuracy_test(col, model)
        return

    # -- 생성
    target = 9800 if args.full else args.target
    run_generate(target, resume=args.resume)

    # -- 자동 임베딩
    if OUTPUT_JSONL.exists():
        print("\n임베딩 자동 시작...")
        embed_and_store()


if __name__ == "__main__":
    main()
