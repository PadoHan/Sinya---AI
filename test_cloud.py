import requests
import json

# 1. 주인님의 Supabase 정보로 덮어쓰세요!
SUPABASE_URL = "https://srhvyhvcpmwkqdihpymv.supabase.co"
SUPABASE_KEY = "sb_publishable_CMQUGVEFwiArS-csbbQIgA_u3GjvVtI"

def test_connection_direct():
    print("🚀 클라우드 서버와 [다이렉트] 교신 시도 중...")
    
    # 2. 데이터를 넣을 목적지 (history 테이블)
    url = f"{SUPABASE_URL}/rest/v1/history"
    
    # 3. 신분증 제시 (Headers)
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation" # 저장된 결과를 다시 돌려달라는 옵션
    }
    
    # 4. 서버로 보낼 테스트 메시지
    test_data = {
        "sender": "나",
        "content": "신아, 내 목소리 들려? 다이렉트 통신 테스트 중이야.",
        "emotion": "excited",
        "tags": "#테스트, #다이렉트"
    }
    
    try:
        # POST 방식으로 데이터 쏘기!
        response = requests.post(url, headers=headers, json=test_data)
        
        # 201은 서버가 '생성 완료(Created)'를 뜻하는 성공 코드입니다.
        if response.status_code == 201:
            print("✅ 연동 대성공! 무거운 라이브러리 없이 서버를 뚫었습니다.")
            print(f"서버가 받은 데이터: {response.json()[0]['content']}")
        else:
            print(f"❌ 데이터 전송 실패 (상태 코드: {response.status_code})")
            print(f"이유: {response.text}")
    except Exception as e:
        print(f"🚨 에러 발생: {e}")

if __name__ == "__main__":
    test_connection_direct()