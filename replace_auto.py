"""Replace _run_automate, _execute_code, _register_scheduler in app.py"""
import re

# Build the new block line by line — no embedded \n in string literals
L = [
    "    def _run_automate(self, text: str, source: str):",
    '        """자동화: 코드생성->안전검증->테스트(3회)->스케줄등록"""',
    "        brain = self.app.brain",
    "        NL = chr(10)",
    "        def notify(m):",
    '            self.app.root.after(0, lambda: self.app.append_msg("신야 ⚙️", m))',
    '        notify("자동화 코드 생성 중... 요청: " + text[:40])',
    '        if source == "텔레그램":',
    '            threading.Thread(target=lambda: self._tg_send("⚙️ 자동화 코드 생성 중..."), daemon=True).start()',
    "",
    '        tg_token   = self.app.config.get("telegram_token", "")',
    "        tg_chat_id = self.app.admin_chat_id or \"\"",
    "",
    '        def _generate_code(request, error_context=""):',
    '            fix_hint = (NL + "[이전 오류 수정]: " + error_context) if error_context else ""',
    "            prompt_lines = [",
    '                "너는 윈도우 파이썬 자동화 전문가야. 완전한 파이썬 코드만 출력해.",',
    '                "[환경] OS:Windows11, Vault:" + BASE["vault"],',
    "                \"[규칙] 1.완전한코드만 2.try-except포함 3.print('완료')로끝\",",
    "            ]",
    "            prompt = NL.join(prompt_lines) + fix_hint + NL + \"요청: \" + request",
    "            raw = brain._call_quality(prompt, request)",
    "            return re.sub(r'```python|```', '', raw).strip()",
    "",
    '        DANGER = ["os.remove", "shutil.rmtree", "format(", "DROP TABLE", "rm -rf"]',
    "",
    "        code = _generate_code(text)",
    "        if not code:",
    '            notify("❌ 코드 생성 실패"); return',
    "        for d in DANGER:",
    "            if d in code:",
    '                notify("🚫 위험한 코드 차단: " + d); return',
    "",
    '        ts        = datetime.now().strftime("%Y%m%d_%H%M%S")',
    '        safe_name = re.sub(r"[^\\w]", "_", text[:20])',
    '        code_path = os.path.join(BASE["vault"], "auto_" + safe_name + "_" + ts + ".py")',
    '        preview   = code[:300] + ("..." if len(code) > 300 else "")',
    '        notify("생성된 코드 미리보기:" + NL + "```" + NL + preview + NL + "```")',
    "",
    '        last_error = ""',
    "        for attempt in range(3):",
    "            if attempt > 0:",
    '                notify("오류 감지! " + str(attempt+1) + "번째 자동 수정 중...")',
    "                code = _generate_code(text, last_error)",
    "                if not code: break",
    "                for d in DANGER:",
    "                    if d in code:",
    '                        notify("🚫 수정된 코드도 위험 감지"); return',
    '            header = "# 신야 자동화 (시도 " + str(attempt+1) + ")" + NL + "# 요청: " + text + NL + NL',
    '            with open(code_path, "w", encoding="utf-8") as f:',
    "                f.write(header + code)",
    "            try:",
    "                result = subprocess.run(",
    '                    ["python", code_path], capture_output=True,',
    '                    text=True, timeout=10, encoding="utf-8", errors="ignore"',
    "                )",
    '                err = (result.stderr or "").strip()',
    '                out = (result.stdout or "").strip()',
    "                if result.returncode != 0 and err:",
    "                    last_error = err[:300]; continue",
    "                if out:",
    '                    notify("✅ 테스트 성공! 결과: " + out[:200])',
    "                break",
    "            except subprocess.TimeoutExpired:",
    "                break",
    "            except Exception as e:",
    "                last_error = str(e)[:200]; continue",
    "        else:",
    '            notify("❌ 코드 자동 수정 3회 실패. 오류: " + last_error[:200])',
    '            if source == "텔레그램":',
    '                threading.Thread(target=lambda: self._tg_send("❌ 자동화 실패: " + last_error[:200]), daemon=True).start()',
    "            return",
    "",
    '        is_scheduled = any(k in text for k in ["매일","매주","매달","마다","주기적","자동으로","항상"])',
    "        if is_scheduled:",
    "            self._register_scheduler(text, code_path, source)",
    "        else:",
    "            self._execute_code(code_path, source)",
    "",
    "    def _execute_code(self, code_path: str, source: str):",
    "        NL = chr(10)",
    "        try:",
    '            self.app.root.after(0, lambda: self.app.append_msg("신야 ⚙️", "▶ 코드 실행 중..."))',
    "            result = subprocess.run(",
    '                ["python", code_path], capture_output=True,',
    '                text=True, timeout=30, encoding="utf-8", errors="ignore"',
    "            )",
    '            out = (result.stdout or "")[:500]',
    '            err = (result.stderr or "")[:300]',
    "            if out:",
    '                self.app.root.after(0, lambda o=out: self.app.append_msg("신야 ✅", "실행 결과:" + NL + o))',
    "            if err:",
    '                self.app.root.after(0, lambda e=err: self.app.append_msg("신야", "⚠️ 오류:" + NL + e))',
    '            if source == "텔레그램" and out:',
    '                threading.Thread(target=lambda: self._tg_send("✅ 자동화 완료:" + NL + out), daemon=True).start()',
    "        except subprocess.TimeoutExpired:",
    '            self.app.root.after(0, lambda: self.app.append_msg("신야", "⏱ 시간 초과 → 백그라운드로 계속 실행합니다."))',
    '            subprocess.Popen(["python", code_path])',
    "        except Exception as e:",
    '            _emsg = "❌ 실행 오류: " + str(e)',
    "            self.app.root.after(0, lambda m=_emsg: self.app.append_msg(\"신야\", m))",
    "",
    "    def _register_scheduler(self, text: str, code_path: str, source: str):",
    "        NL = chr(10)",
    "        brain = self.app.brain",
    "        sch_raw = brain._call_fast(",
    "            '스케줄 정보 JSON: {\"time\":\"HH:MM\",\"frequency\":\"daily|weekly\",\"day\":\"MON|TUE|WED|THU|FRI|SAT|SUN\"}',",
    "            text, json_mode=True)",
    "        try:",
    "            m   = re.search(r'\\{.*\\}', sch_raw, re.DOTALL)",
    "            sch = json.loads(m.group()) if m else {}",
    "        except:",
    "            sch = {}",
    '        exec_time = sch.get("time", "09:00")',
    '        frequency = sch.get("frequency", "daily")',
    '        day       = sch.get("day", "MON")',
    '        task_name = "SinYa_" + re.sub(r"[^\\w]", "_", text[:20])',
    "        py_path   = sys.executable",
    '        if frequency == "weekly":',
    "            cmd = ('schtasks /create /tn \"' + task_name + '\" '",
    "                   '/tr \"\\\"' + py_path + '\\\" \\\"' + code_path + '\\\"\" '",
    "                   '/sc weekly /d ' + day + ' /st ' + exec_time + ' /f /rl HIGHEST')",
    "        else:",
    "            cmd = ('schtasks /create /tn \"' + task_name + '\" '",
    "                   '/tr \"\\\"' + py_path + '\\\" \\\"' + code_path + '\\\"\" '",
    "                   '/sc daily /st ' + exec_time + ' /f /rl HIGHEST')",
    "        try:",
    "            result = subprocess.run(cmd, shell=True, capture_output=True,",
    '                                    text=True, encoding="cp949", errors="ignore")',
    "            if result.returncode == 0:",
    '                freq_str = ("매 " + day + "요일") if frequency == "weekly" else "매일"',
    '                msg = ("✅ 자동화 등록 완료!" + NL',
    '                       + "  작업명: " + task_name + NL',
    '                       + "  실행: " + freq_str + " " + exec_time + NL',
    '                       + "  파일: " + os.path.basename(code_path))',
    "                self.app.root.after(0, lambda: self.app.append_msg(\"신야 ✅\", msg))",
    '                VoiceEngine.speak("자동화가 등록되었습니다. 이제 자동으로 실행됩니다.")',
    '                if source == "텔레그램":',
    "                    threading.Thread(target=lambda: self._tg_send(msg), daemon=True).start()",
    "            else:",
    '                err = ((result.stderr or "").strip())[:200]',
    "                self.app.root.after(0, lambda e=err: self.app.append_msg(\"신야\", \"❌ 스케줄 등록 실패: \" + e))",
    "        except Exception as e:",
    '            _emsg = "❌ 스케줄러 오류: " + str(e)',
    "            self.app.root.after(0, lambda m=_emsg: self.app.append_msg(\"신야\", m))",
    "",
]

NEW_BLOCK = "\n".join(L) + "\n"

with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

run_auto_start  = None
after_reg_sched = None

for i, line in enumerate(lines):
    if '    def _run_automate(self' in line and run_auto_start is None:
        run_auto_start = i

for i in range(len(lines) - 1, -1, -1):
    if '    def _register_scheduler(self' in lines[i]:
        for j in range(i + 5, len(lines)):
            l = lines[j]
            if (l.startswith('# ==') or
                    (l.startswith('    def ') and j > i + 5) or
                    l.startswith('class ')):
                after_reg_sched = j
                break
        break

print(f"Replacing lines {run_auto_start+1} to {after_reg_sched}")

new_lines = lines[:run_auto_start] + [NEW_BLOCK] + lines[after_reg_sched:]

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Done")
