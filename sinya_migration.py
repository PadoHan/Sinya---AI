"""
sinya_migration.py — 신야 데이터 마이그레이션 시스템 v1.0
==========================================================
app.py 업데이트 시 학습 데이터 100% 보존.

  DataVersion     : 버전 추적 (app_version + data_version)
  MigrationBackup : 마이그레이션 전 자동 백업 / 실패 시 복구
  DataValidator   : 각 JSON 파일 스키마 호환성 검사
  MigrationRunner : v1→v2→v3... 순차 마이그레이션 실행
  MigrationEngine : 전체 흐름 오케스트레이터 (부트로더에서 호출)
"""

import os, json, shutil, hashlib, logging, re
from datetime import datetime
from typing import Optional

# ── 경로 ────────────────────────────────────────────────────
_BASE        = os.path.dirname(os.path.abspath(__file__))
_BRAIN       = os.path.join(_BASE, "sinya_brain")
_META_DIR    = os.path.join(_BRAIN, "meta")
_BACKUP_ROOT = os.path.join(_BASE, "migration_backups")
_VERSION_FILE = os.path.join(_META_DIR, "version.json")

os.makedirs(_META_DIR,    exist_ok=True)
os.makedirs(_BACKUP_ROOT, exist_ok=True)

# ── 로깅 ────────────────────────────────────────────────────
logger = logging.getLogger("sinya_migration")
logger.setLevel(logging.DEBUG)
_log_path = os.path.join(_META_DIR, "migration.log")
_fh = logging.FileHandler(_log_path, encoding="utf-8")
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_fh)

# ── 현재 앱/데이터 버전 상수 ─────────────────────────────
APP_VERSION  = "10.1"
DATA_VERSION = 3          # 정수로 관리 — 마이그레이션 스텝 번호


# ──────────────────────────────────────────────────────────────
# 1. DataVersion — 버전 읽기/쓰기
# ──────────────────────────────────────────────────────────────
class DataVersion:

    @staticmethod
    def load() -> dict:
        try:
            if os.path.exists(_VERSION_FILE):
                with open(_VERSION_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    @staticmethod
    def save(app_version: str, data_version: int):
        data = {
            "app_version":  app_version,
            "data_version": data_version,
            "last_update":  datetime.now().strftime("%Y-%m-%d"),
            "updated_at":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        try:
            with open(_VERSION_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[DataVersion.save] {e}")

    @staticmethod
    def get_data_version() -> int:
        """저장된 데이터 버전 반환. 없으면 0."""
        v = DataVersion.load()
        raw = v.get("data_version", 0)
        try:
            return int(raw)
        except (ValueError, TypeError):
            return 0


# ──────────────────────────────────────────────────────────────
# 2. MigrationBackup — 백업 & 복구
# ──────────────────────────────────────────────────────────────
class MigrationBackup:
    """
    마이그레이션 전 전체 데이터 스냅샷.
    실패 시 자동 복구 (롤백).
    백업은 최대 10개 유지.
    """

    @staticmethod
    def _backup_dir(tag: str) -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return os.path.join(_BACKUP_ROOT, f"{tag}_{ts}")

    @classmethod
    def create(cls, tag: str = "pre_migration") -> str:
        """
        보호 대상 파일·폴더 전체를 스냅샷으로 저장.
        Returns backup directory path.
        """
        bdir = cls._backup_dir(tag)
        os.makedirs(bdir, exist_ok=True)

        targets = [
            # sinya_brain 전체
            os.path.join(_BASE, "sinya_brain"),
            # 단독 JSON 파일들
            os.path.join(_BASE, "memory.json"),
            os.path.join(_BASE, "recipes.json"),
            os.path.join(_BASE, "user_profile.json"),
            os.path.join(_BASE, "user_language_patterns.json"),
            os.path.join(_BASE, "proactive_patterns.json"),
            os.path.join(_BASE, "error_patterns.json"),
            os.path.join(_BASE, "improvement_log.json"),
        ]

        backed = []
        for src in targets:
            if not os.path.exists(src):
                continue
            dst_name = os.path.basename(src)
            dst      = os.path.join(bdir, dst_name)
            try:
                if os.path.isdir(src):
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)
                backed.append(dst_name)
            except Exception as e:
                logger.warning(f"[Backup] {dst_name} 백업 실패: {e}")

        # 백업 메타
        meta = {
            "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "tag": tag,
            "files": backed,
            "data_version_before": DataVersion.get_data_version(),
        }
        with open(os.path.join(bdir, "_backup_meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        logger.info(f"[Backup] 생성 완료: {bdir} ({len(backed)}개 항목)")
        cls._prune_old_backups()
        return bdir

    @classmethod
    def restore(cls, backup_dir: str) -> bool:
        """
        백업 폴더에서 원본 경로로 복구.
        Returns True on success.
        """
        if not os.path.isdir(backup_dir):
            logger.error(f"[Backup] 복구 대상 없음: {backup_dir}")
            return False

        meta_path = os.path.join(backup_dir, "_backup_meta.json")
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            files = meta.get("files", [])
        except Exception:
            # 메타 없으면 전체 파일 복구 시도
            files = [n for n in os.listdir(backup_dir) if n != "_backup_meta.json"]

        ok_count = 0
        for name in files:
            src = os.path.join(backup_dir, name)
            dst = os.path.join(_BASE, name)
            try:
                if os.path.isdir(src):
                    if os.path.exists(dst):
                        shutil.rmtree(dst)
                    shutil.copytree(src, dst)
                else:
                    shutil.copy2(src, dst)
                ok_count += 1
            except Exception as e:
                logger.error(f"[Backup.restore] {name}: {e}")

        logger.info(f"[Backup] 복구 완료: {ok_count}/{len(files)}개")
        return ok_count == len(files)

    @staticmethod
    def list_backups() -> list:
        dirs = []
        for name in sorted(os.listdir(_BACKUP_ROOT), reverse=True):
            full = os.path.join(_BACKUP_ROOT, name)
            if os.path.isdir(full):
                meta_path = os.path.join(full, "_backup_meta.json")
                meta = {}
                if os.path.exists(meta_path):
                    try:
                        with open(meta_path, encoding="utf-8") as f:
                            meta = json.load(f)
                    except Exception:
                        pass
                dirs.append({"path": full, "name": name, "meta": meta})
        return dirs

    @staticmethod
    def _prune_old_backups(keep: int = 10):
        """오래된 백업 삭제 (최대 keep개 유지)"""
        all_dirs = sorted(
            [os.path.join(_BACKUP_ROOT, d) for d in os.listdir(_BACKUP_ROOT)
             if os.path.isdir(os.path.join(_BACKUP_ROOT, d))],
            reverse=True
        )
        for old in all_dirs[keep:]:
            try:
                shutil.rmtree(old)
                logger.info(f"[Backup] 오래된 백업 삭제: {old}")
            except Exception:
                pass


# ──────────────────────────────────────────────────────────────
# 3. DataValidator — 스키마 호환성 검사
# ──────────────────────────────────────────────────────────────
class DataValidator:
    """
    각 JSON 파일이 현재 버전이 기대하는 구조인지 검사.
    누락 키·타입 불일치를 감지.
    """

    # 각 파일의 필수 최상위 키 (없으면 자동 추가)
    _SCHEMAS = {
        "sinya_brain/core/patterns.json": {
            "success": dict, "failure": dict, "methods": dict
        },
        "sinya_brain/core/knowledge.json": {
            "key_facts": list, "weak_areas": list
        },
        "sinya_brain/core/faq_cache.json": {},        # 임의 키 허용
        "sinya_brain/personal/patterns.json": {
            "query_freq": dict, "action_freq": dict,
            "sequences": list, "frequent_targets": dict
        },
        "sinya_brain/personal/preferences.json": {
            "liked": list, "disliked": list, "corrections": dict
        },
        "sinya_brain/personal/expertise.json": {
            "domains": dict
        },
        "sinya_brain/knowledge_graph/entities.json":  {},
        "sinya_brain/knowledge_graph/relations.json": {},
        "sinya_brain/meta/learning_stats.json": {
            "strategies": dict, "total_events": int
        },
        "memory.json": {
            "history": list
        },
        "user_language_patterns.json": {
            "preferred_length": str, "auto_actions": list,
            "phrase_freq": dict, "style": str
        },
    }

    @classmethod
    def check_all(cls) -> dict:
        """
        Returns {
            "ok": bool,
            "issues": list[str],   # 발견된 문제
            "fixable": list[str],  # 자동 수정 가능한 항목
        }
        """
        issues  = []
        fixable = []

        for rel_path, schema in cls._SCHEMAS.items():
            full = os.path.join(_BASE, rel_path)
            if not os.path.exists(full):
                continue   # 파일 없으면 새로 생성됨 — OK

            try:
                with open(full, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except json.JSONDecodeError as e:
                issues.append(f"JSON 파싱 오류: {rel_path} ({e})")
                fixable.append(rel_path)   # 빈 구조로 재생성 가능
                continue
            except Exception as e:
                issues.append(f"읽기 오류: {rel_path} ({e})")
                continue

            for key, expected_type in schema.items():
                if key not in data:
                    issues.append(f"누락 키: {rel_path} → '{key}'")
                    fixable.append(f"{rel_path}:{key}")
                elif not isinstance(data[key], expected_type):
                    issues.append(
                        f"타입 불일치: {rel_path} → '{key}' "
                        f"(기대: {expected_type.__name__}, "
                        f"실제: {type(data[key]).__name__})"
                    )
                    fixable.append(f"{rel_path}:{key}")

        return {
            "ok":      len(issues) == 0,
            "issues":  issues,
            "fixable": fixable,
        }

    @classmethod
    def auto_fix(cls, fixable: list) -> list:
        """
        fixable 목록을 자동으로 수정.
        누락 키 → 기본값 추가.
        파싱 오류 → 빈 구조로 재생성.
        Returns list of fixed items.
        """
        _DEFAULTS = {
            dict: {}, list: [], str: "", int: 0, float: 0.0, bool: False
        }
        fixed = []

        # 파일 단위 처리
        file_issues  = [f for f in fixable if ":" not in f]
        field_issues = [f for f in fixable if ":" in f]

        for rel_path in file_issues:
            full = os.path.join(_BASE, rel_path)
            schema = cls._SCHEMAS.get(rel_path, {})
            default_data = {k: _DEFAULTS.get(t, {}) for k, t in schema.items()}
            try:
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8") as f:
                    json.dump(default_data, f, ensure_ascii=False, indent=2)
                fixed.append(rel_path)
                logger.info(f"[Validator] 파일 재생성: {rel_path}")
            except Exception as e:
                logger.error(f"[Validator] 재생성 실패: {rel_path}: {e}")

        for item in field_issues:
            rel_path, key = item.split(":", 1)
            if rel_path in file_issues:
                continue   # 이미 재생성됨
            full = os.path.join(_BASE, rel_path)
            schema = cls._SCHEMAS.get(rel_path, {})
            expected_type = schema.get(key)
            if not expected_type or not os.path.exists(full):
                continue
            try:
                with open(full, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data[key] = _DEFAULTS.get(expected_type, None)
                with open(full, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                fixed.append(item)
                logger.info(f"[Validator] 키 추가: {rel_path} → '{key}'")
            except Exception as e:
                logger.error(f"[Validator] 키 수정 실패: {item}: {e}")

        return fixed


# ──────────────────────────────────────────────────────────────
# 4. MigrationRunner — 버전별 마이그레이션 스텝
# ──────────────────────────────────────────────────────────────
class MigrationRunner:
    """
    v_from → v_to 순차 실행.
    각 스텝은 독립적으로 실패 처리.
    """

    @classmethod
    def migrate(cls, from_version: int, to_version: int) -> dict:
        """
        from_version+1 ~ to_version 까지 순차 실행.
        Returns {"success": bool, "applied": list, "errors": list}
        """
        applied = []
        errors  = []

        for v in range(from_version + 1, to_version + 1):
            method_name = f"_step_v{v}"
            fn = getattr(cls, method_name, None)
            if fn is None:
                logger.info(f"[Migration] v{v} 스텝 없음 — 건너뜀")
                applied.append(f"v{v}:skipped")
                continue
            try:
                fn()
                applied.append(f"v{v}:ok")
                logger.info(f"[Migration] v{v} 완료")
            except Exception as e:
                errors.append(f"v{v}:{e}")
                logger.error(f"[Migration] v{v} 실패: {e}")
                break   # 중단 — 롤백 트리거

        return {
            "success": len(errors) == 0,
            "applied": applied,
            "errors":  errors,
        }

    # ── v1: 초기 구조 생성 ──────────────────────────────
    @staticmethod
    def _step_v1():
        """v0 → v1: sinya_brain 폴더 구조 초기화"""
        dirs = [
            os.path.join(_BRAIN, "core"),
            os.path.join(_BRAIN, "personal"),
            os.path.join(_BRAIN, "knowledge_graph"),
            os.path.join(_BRAIN, "meta"),
            os.path.join(_BRAIN, "logs"),
        ]
        for d in dirs:
            os.makedirs(d, exist_ok=True)

        # core/patterns.json 초기 구조
        p = os.path.join(_BRAIN, "core", "patterns.json")
        if not os.path.exists(p):
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"success": {}, "failure": {}, "methods": {}},
                          f, ensure_ascii=False, indent=2)

        # personal/patterns.json
        p2 = os.path.join(_BRAIN, "personal", "patterns.json")
        if not os.path.exists(p2):
            with open(p2, "w", encoding="utf-8") as f:
                json.dump({"query_freq": {}, "action_freq": {},
                           "sequences": [], "frequent_targets": {}},
                          f, ensure_ascii=False, indent=2)

    # ── v2: memory.json 구조 표준화 ──────────────────────
    @staticmethod
    def _step_v2():
        """v1 → v2: memory.json history 배열 보장"""
        mem_path = os.path.join(_BASE, "memory.json")
        if not os.path.exists(mem_path):
            return
        with open(mem_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        changed = False
        # history가 없거나 list가 아니면 초기화
        if not isinstance(data.get("history"), list):
            data["history"] = []
            changed = True
        # 각 항목에 time 필드 보장
        for entry in data["history"]:
            if isinstance(entry, dict) and "time" not in entry:
                entry["time"] = "2000-01-01 00:00:00"
                changed = True

        if changed:
            with open(mem_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

    # ── v3: sinya_evolution 스키마 마이그레이션 ──────────
    @staticmethod
    def _step_v3():
        """v2 → v3: expertise.json primary 필드 보장 + faq_cache 초기화"""
        # expertise.json
        exp_path = os.path.join(_BRAIN, "personal", "expertise.json")
        if os.path.exists(exp_path):
            with open(exp_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "primary" not in data:
                domains = data.get("domains", {})
                data["primary"] = max(domains, key=lambda x: domains[x]) if domains else None
                with open(exp_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

        # core/knowledge.json weak_areas 보장
        k_path = os.path.join(_BRAIN, "core", "knowledge.json")
        if os.path.exists(k_path):
            with open(k_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            changed = False
            for field, default in [("key_facts", []), ("weak_areas", []),
                                   ("success_rates", {}), ("top_actions", [])]:
                if field not in data:
                    data[field] = default
                    changed = True
            if changed:
                with open(k_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

        # proactive_patterns.json 구조 보장
        pp_path = os.path.join(_BASE, "proactive_patterns.json")
        if os.path.exists(pp_path):
            with open(pp_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "weekly" not in data:
                data["weekly"] = {}
                with open(pp_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

    # ── 미래 버전 추가 템플릿 ─────────────────────────────
    # @staticmethod
    # def _step_v4():
    #     """v3 → v4: [새 기능 추가 시 여기에 마이그레이션 로직]"""
    #     pass


# ──────────────────────────────────────────────────────────────
# 5. MigrationEngine — 전체 흐름 오케스트레이터
# ──────────────────────────────────────────────────────────────
class MigrationEngine:
    """
    앱 시작 시 한 번 호출.
    1. 버전 확인
    2. 마이그레이션 필요 여부 판단
    3. 백업 생성
    4. 마이그레이션 실행
    5. 스키마 검증 + 자동 수정
    6. 버전 업데이트
    7. 실패 시 자동 롤백
    """

    @classmethod
    def run(cls) -> dict:
        """
        Returns {
            "migrated": bool,     # 마이그레이션 실행됨
            "success": bool,
            "from_v": int,
            "to_v": int,
            "backup_dir": str,
            "message": str,
        }
        """
        current_data_v = DataVersion.get_data_version()
        target_data_v  = DATA_VERSION

        result = {
            "migrated":   False,
            "success":    True,
            "from_v":     current_data_v,
            "to_v":       target_data_v,
            "backup_dir": "",
            "message":    "",
        }

        logger.info(f"[MigrationEngine] 시작 — 데이터 버전: {current_data_v} → {target_data_v}")

        # ── 버전 동일 → 스키마 검증만 ──────────────────────
        if current_data_v == target_data_v:
            val = DataValidator.check_all()
            if not val["ok"]:
                fixed = DataValidator.auto_fix(val["fixable"])
                result["message"] = (f"스키마 자동 수정 {len(fixed)}건 완료")
                logger.info(f"[MigrationEngine] 스키마 수정: {fixed}")
            else:
                result["message"] = "최신 버전 — 마이그레이션 불필요"
            return result

        # ── 버전 낮음 → 마이그레이션 필요 ─────────────────
        result["migrated"] = True

        # Step 1: 백업
        backup_dir = ""
        try:
            backup_dir = MigrationBackup.create(
                tag=f"v{current_data_v}_to_v{target_data_v}"
            )
            result["backup_dir"] = backup_dir
            logger.info(f"[MigrationEngine] 백업 완료: {backup_dir}")
        except Exception as e:
            logger.error(f"[MigrationEngine] 백업 실패: {e}")
            result["success"] = False
            result["message"]  = f"백업 실패로 마이그레이션 중단: {e}"
            return result

        # Step 2: 마이그레이션 실행
        migration_result = MigrationRunner.migrate(current_data_v, target_data_v)

        if not migration_result["success"]:
            logger.error(f"[MigrationEngine] 마이그레이션 실패: {migration_result['errors']}")
            # 롤백
            restored = MigrationBackup.restore(backup_dir)
            if restored:
                msg = (f"마이그레이션 실패 → 백업 복구 완료\n"
                       f"오류: {migration_result['errors']}")
            else:
                msg = (f"마이그레이션 실패 + 복구 실패!\n"
                       f"수동 복구: {backup_dir}")
            result["success"] = False
            result["message"]  = msg
            return result

        # Step 3: 스키마 검증 + 자동 수정
        val = DataValidator.check_all()
        if not val["ok"]:
            fixed = DataValidator.auto_fix(val["fixable"])
            logger.info(f"[MigrationEngine] 스키마 자동 수정: {fixed}")

        # Step 4: 버전 업데이트
        DataVersion.save(APP_VERSION, target_data_v)

        applied_str = ", ".join(migration_result["applied"])
        result["message"] = (
            f"마이그레이션 성공! v{current_data_v} → v{target_data_v}\n"
            f"적용: {applied_str}\n"
            f"백업: {os.path.basename(backup_dir)}"
        )
        logger.info(f"[MigrationEngine] 완료: {result['message']}")
        return result

    @classmethod
    def force_backup(cls) -> str:
        """수동 백업 (사용자 요청 또는 업데이트 전)"""
        return MigrationBackup.create(tag="manual")

    @classmethod
    def list_backups(cls) -> list:
        return MigrationBackup.list_backups()

    @classmethod
    def restore_backup(cls, backup_dir: str) -> bool:
        return MigrationBackup.restore(backup_dir)

    @classmethod
    def get_status(cls) -> str:
        """현재 마이그레이션 상태 요약 문자열"""
        v       = DataVersion.load()
        backups = MigrationBackup.list_backups()
        val     = DataValidator.check_all()

        lines = [
            "🗄️ **데이터 마이그레이션 현황**\n",
            f"앱 버전: {v.get('app_version', '?')}",
            f"데이터 버전: v{v.get('data_version', 0)} / 최신 v{DATA_VERSION}",
            f"마지막 업데이트: {v.get('last_update', '없음')}",
            f"스키마 상태: {'✅ 정상' if val['ok'] else '⚠️ 문제 ' + str(len(val['issues'])) + '건'}",
            f"백업 개수: {len(backups)}개",
        ]
        if backups:
            latest = backups[0]
            lines.append(f"최신 백업: {latest['name']}")
        if not val["ok"]:
            lines.append("발견된 문제:")
            for issue in val["issues"][:5]:
                lines.append(f"  • {issue}")
        return "\n".join(lines)
