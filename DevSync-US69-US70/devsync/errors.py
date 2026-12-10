"""Every user-facing message exists in English and Arabic.

Messages marked SPEC are copied verbatim from the two stories.
Messages marked EXTRA cover situations the stories leave unspecified.
"""

MESSAGES = {
    # ---- US-69 (SPEC) ----
    "not_team_lead": ("Only the Team Lead can use this feature",
                      "يمكن لقائد الفريق فقط استخدام هذه الميزة"),
    "team_full": ("Your team has reached the maximum number of members",
                  "وصل فريقك إلى الحد الأقصى لعدد الأعضاء"),
    "choose_target": ("Choose a project or at least one skill",
                      "اختر مشروعًا أو مهارة واحدة على الأقل"),
    "too_many_skills": ("You can choose up to 5 skills",
                        "يمكنك اختيار 5 مهارات كحد أقصى"),
    "project_not_open": ("This project is no longer open",
                         "لم يعد هذا المشروع مفتوحًا"),
    "analysis_failed": ("The analysis could not be completed. Please try again later",
                        "تعذر إكمال التحليل، يرجى المحاولة لاحقًا"),
    "already_invited": ("This developer already has a pending invitation",
                        "لدى هذا المطور دعوة معلقة بالفعل"),
    # ---- US-70 (SPEC) ----
    "save_failed": ("Your feedback could not be saved. Please try again",
                    "تعذر حفظ تقييمك، يرجى المحاولة مرة أخرى"),
    "too_many_feedbacks": ("You sent too many feedbacks. Try again later",
                           "أرسلت تقييمات كثيرة، حاول لاحقًا"),
    "account_suspended": ("Your account is suspended and cannot send feedback",
                          "حسابك موقوف ولا يمكنه إرسال تقييمات"),
    "invalid_reason": ("Choose one of the listed reasons",
                       "اختر سببًا من الأسباب المعروضة"),
    "comment_too_long": ("The comment cannot exceed 300 characters",
                         "لا يمكن أن يتجاوز التعليق 300 حرف"),
    "undo_failed": ("The action could not be undone. Please try again",
                    "تعذر التراجع عن الإجراء، يرجى المحاولة مرة أخرى"),
    # ---- EXTRA (not in the stories) ----
    "unauthorized": ("Please sign in", "يرجى تسجيل الدخول"),
    "forbidden": ("You are not allowed to do this", "غير مسموح لك بهذا الإجراء"),
    "not_found": ("Not found", "غير موجود"),
    "invalid_request": ("The request is invalid", "الطلب غير صالح"),
    "team_disbanded": ("This team has been disbanded", "تم حل هذا الفريق"),
    "cannot_invite": ("This developer cannot be invited", "لا يمكن دعوة هذا المطور"),
    "server_error": ("Something went wrong. Please try again later",
                     "حدث خطأ ما، يرجى المحاولة لاحقًا"),
}


class ApiError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status = status
        self.code = code

    def payload(self):
        en, ar = MESSAGES[self.code]
        return {"error": {"code": self.code, "message": {"en": en, "ar": ar}}}
