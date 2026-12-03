"""
us67_weights.py  -  DEVSYNC-US-67  Adjust Matching Weights
Business rules only (no UI). In the real backend the same rules go into the Matching Service (FastAPI).
"""
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

try:
    from .matching_core import FACTORS, DEFAULT_WEIGHTS, rank_matches
except ImportError:
    from matching_core import FACTORS, DEFAULT_WEIGHTS, rank_matches

# ------------------------------------------------------------------ rules (from the story)
STEP = 5
MIN_REQUIRED = 30                 # required skills weight >= 30
MAX_CHANGES_PER_HOUR = 10
WINDOW_SECONDS = 3600
FORBIDDEN_FACTORS = {"name", "photo", "gender", "age", "nationality", "country"}

FACTOR_LABELS = {
    "required": ("Required skills", "المهارات المطلوبة"),
    "preferred": ("Preferred skills", "المهارات المفضلة"),
    "experience": ("Experience", "الخبرة"),
    "availability": ("Availability", "التوفر"),
    "quality": ("Profile quality", "جودة الملف"),
}

# The story says: values are PROPOSALS (open item) -> keep them here, easy to change or delete
PRESETS = {
    "Skills First":       {"required": 60, "preferred": 15, "experience": 10, "availability": 10, "quality": 5},
    "Availability First": {"required": 35, "preferred": 5,  "experience": 10, "availability": 40, "quality": 10},
}

MSG = {  # code: (EN, AR)  -  texts copied from the story
    "not_owner": ("You are not allowed to change the weights of this project", "غير مسموح لك بتغيير أوزان هذا المشروع"),
    "not_open": ("Weights can be changed only for open projects", "يمكن تغيير الأوزان للمشاريع المفتوحة فقط"),
    "total_not_100": ("The total must be 100. Current total: {n}", "يجب أن يكون المجموع 100. المجموع الحالي: {n}"),
    "required_too_low": ("The importance of required skills cannot be lower than {n}", "لا يمكن أن تقل أهمية المهارات المطلوبة عن {n}"),
    "invalid_value": ("Enter a value between 0 and 100 in steps of 5", "أدخل قيمة بين 0 و100 بخطوات من 5"),
    "too_many_changes": ("You changed the weights too many times. Try again later", "قمت بتغيير الأوزان مرات كثيرة، حاول لاحقًا"),
    "save_failed": ("Weights could not be saved. Please try again", "تعذر حفظ الأوزان، يرجى المحاولة مرة أخرى"),
    "project_changed": ("The project was changed. Reload and try again", "تم تعديل المشروع، أعد التحميل وحاول مرة أخرى"),
    "success": ("Weights applied. Your matches were updated", "تم تطبيق الأوزان وتحديث المطابقات"),
    "confirm_reset": ("Go back to the default importance?", "هل تريد العودة إلى الأهمية الافتراضية؟"),
    # not in the story - my addition, the story only says "the request is refused" (AC13)
    "factor_not_allowed": ("These factors cannot be used for ranking", "لا يمكن استخدام هذه العوامل في الترتيب"),
    "no_change": ("Nothing changed", "لا يوجد تغيير"),
}


@dataclass
class Result:
    ok: bool
    code: str
    message_en: str = ""
    message_ar: str = ""
    weights: Optional[dict] = None
    label: Optional[str] = None
    custom: Optional[bool] = None
    version: Optional[int] = None


def _msg(code, **kw):
    en, ar = MSG[code]
    return en.format(**kw), ar.format(**kw)


# ------------------------------------------------------------------ validation (pure function)
def validate_weights(weights, min_required=MIN_REQUIRED):
    """Return a list of (code, kwargs). Empty list = valid."""
    errors = []
    keys = set(weights)
    if keys & FORBIDDEN_FACTORS or keys - set(FACTORS):          # AC13: unknown/forbidden keys -> refuse everything
        return [("factor_not_allowed", {})]
    if keys != set(FACTORS):
        return [("invalid_value", {})]

    clean = {}
    for k in FACTORS:
        v = weights[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != int(v):
            return [("invalid_value", {})]
        v = int(v)
        if v < 0 or v > 100 or v % STEP != 0:
            return [("invalid_value", {})]
        clean[k] = v

    if clean["required"] < min_required:
        errors.append(("required_too_low", {"n": min_required}))
    total = sum(clean.values())
    if total != 100:
        errors.append(("total_not_100", {"n": total}))
    return errors


def detect_label(weights, default_weights):
    """'Balanced' = the platform default. Any other value = 'Custom' (AC7)."""
    if dict(weights) == dict(default_weights):
        return "Balanced"
    for name, preset in PRESETS.items():
        if dict(weights) == preset:
            return name
    return "Custom"


def preset_weights(name, default_weights):
    return dict(default_weights) if name == "Balanced" else dict(PRESETS[name])


# ------------------------------------------------------------------ service
class WeightsService:
    """In-memory store. In the real system: a table `project_matching_weights` (project_id, w_required ... , version)."""

    def __init__(self, platform_default=None, clock=time.time):
        self._default = dict(platform_default or DEFAULT_WEIGHTS)
        self._custom = {}        # project_id -> weights   (only the CURRENT value is kept, no history)
        self._version = {}       # project_id -> int
        self._times = {}         # project_id -> deque of apply timestamps
        self._clock = clock
        self.fail_next_save = False   # test hook (AC17)

    # ---- platform default (US-65, admin)
    @property
    def platform_default(self):
        return dict(self._default)

    def set_platform_default(self, weights):
        errs = validate_weights(weights)
        if errs:
            raise ValueError(errs)
        self._default = dict(weights)

    # ---- reads
    def effective_weights(self, project_id):
        """Custom weights if the client set them, otherwise the CURRENT platform default (AC8, AC9)."""
        return dict(self._custom.get(project_id, self._default))

    def has_custom_mark(self, project_id):
        """The 'Custom weights' mark = weights are not the default ones."""
        return self.effective_weights(project_id) != self._default

    def version(self, project_id):
        return self._version.get(project_id, 0)

    # ---- access (same two checks as the story, Step 2)
    @staticmethod
    def _access_error(project, requester_id):
        if project["owner_user_id"] != requester_id:
            return "not_owner"
        if project["status"] != "Open":
            return "not_open"
        return None

    def open_screen(self, project, requester_id):
        code = self._access_error(project, requester_id)
        if code:
            en, ar = _msg(code)
            return Result(False, code, en, ar)
        w = self.effective_weights(project["project_id"])
        return Result(True, "ok", weights=w, label=detect_label(w, self._default),
                      custom=self.has_custom_mark(project["project_id"]),
                      version=self.version(project["project_id"]))

    # ---- live check used by the sliders (AC4, AC5, AC6, AC11)
    def check_live(self, project_id, new_weights):
        errs = validate_weights(new_weights)
        numeric = [v for v in new_weights.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
        total = sum(numeric) if len(numeric) == len(new_weights) else None
        apply_enabled = (not errs) and dict(new_weights) != self.effective_weights(project_id)
        return {"errors": [_msg(c, **kw) for c, kw in errs], "total": total,
                "left": None if total is None else 100 - total, "apply_enabled": apply_enabled}

    # ---- apply
    def apply(self, project, requester_id, new_weights, expected_version=None):
        pid = project["project_id"]
        code = self._access_error(project, requester_id)
        if code:
            return Result(False, code, *_msg(code))

        errs = validate_weights(new_weights)
        if errs:
            c, kw = errs[0]
            return Result(False, c, *_msg(c, **kw))

        new_weights = {k: int(new_weights[k]) for k in FACTORS}
        if new_weights == self.effective_weights(pid):                       # AC11
            return Result(False, "no_change", *_msg("no_change"))

        now = self._clock()                                                  # AC15
        q = self._times.setdefault(pid, deque())
        while q and now - q[0] >= WINDOW_SECONDS:
            q.popleft()
        if len(q) >= MAX_CHANGES_PER_HOUR:
            return Result(False, "too_many_changes", *_msg("too_many_changes"))

        if expected_version is not None and expected_version != self.version(pid):   # AC17
            return Result(False, "project_changed", *_msg("project_changed"))

        try:
            if self.fail_next_save:
                self.fail_next_save = False
                raise IOError("simulated DB failure")
            self._custom[pid] = new_weights
            self._version[pid] = self.version(pid) + 1
            q.append(now)
        except Exception:
            return Result(False, "save_failed", *_msg("save_failed"), weights=self.effective_weights(pid))  # old weights stay

        return Result(True, "success", *_msg("success"), weights=new_weights,
                      label=detect_label(new_weights, self._default), custom=self.has_custom_mark(pid),
                      version=self.version(pid))

    # ---- reset (AC10)
    def reset(self, project, requester_id, confirmed=False):
        code = self._access_error(project, requester_id)
        if code:
            return Result(False, code, *_msg(code))
        if not confirmed:
            return Result(False, "confirm_reset", *_msg("confirm_reset"))
        pid = project["project_id"]
        self._custom.pop(pid, None)
        self._version[pid] = self.version(pid) + 1
        return Result(True, "success", *_msg("success"), weights=self.effective_weights(pid),
                      label="Balanced", custom=False, version=self.version(pid))

    # ---- ranking again with the effective weights
    def ranking(self, project, candidates, interactions):
        return rank_matches(project, candidates, interactions, weights=self.effective_weights(project["project_id"]))
