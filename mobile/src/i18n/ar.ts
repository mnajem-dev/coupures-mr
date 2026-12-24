import type { TranslationKey } from "./fr";

// Le type oblige à traduire chaque clé de fr.ts : une clé oubliée fait échouer tsc.
export const ar: Record<TranslationKey, string> = {
  "common.loading": "جارٍ التحميل…",
  "common.retry": "إعادة المحاولة",
  "common.cancel": "إلغاء",
  "common.save": "حفظ",
  "common.language": "اللغة",
  "common.demo": "وضع تجريبي: بيانات وهمية، دون أي اتصال بالخادم.",
  "common.account": "حسابي",

  "field.phone": "رقم الهاتف",
  "field.phoneHint": "36 00 00 00",
  "field.password": "كلمة المرور",
  "field.fullName": "الاسم الكامل",

  "login.title": "تسجيل الدخول",
  "login.intro": "سجّل الدخول للإبلاغ عن انقطاع ومتابعة أحيائك.",
  "login.submit": "دخول",
  "login.toRegister": "إنشاء حساب",
  "login.invalid": "رقم الهاتف أو كلمة المرور غير صحيحة.",

  "register.title": "إنشاء حساب",
  "register.intro": "الاسم الكامل ورقم الهاتف وكلمة المرور إلزامية.",
  "register.submit": "إنشاء حسابي",
  "register.toLogin": "لدي حساب بالفعل",
  "register.phoneTaken": "هذا الرقم مرتبط بحساب موجود.",

  "profile.title": "الملف الشخصي",
  "profile.saved": "تم حفظ الملف الشخصي.",
  "profile.subscriptions": "اشتراكاتي",
  "profile.logout": "تسجيل الخروج",

  "subscriptions.title": "الاشتراكات",
  "subscriptions.intro": "تلقَّ تنبيهات عن الانقطاعات في الأحياء التي تتابعها.",
  "subscriptions.empty": "لا تتابع أي حي بعد.",
  "subscriptions.add": "إضافة حي",
  "subscriptions.choose": "اختر حيًّا",
  "subscriptions.allFollowed": "أنت تتابع جميع الأحياء.",
  "subscriptions.types": "نوع الانقطاع",
  "subscriptions.notifyEnd": "عند عودة الخدمة",
  "subscriptions.notifyEndOn": "التنبيه عند عودة الخدمة",
  "subscriptions.notifyEndOff": "عدم التنبيه عند عودة الخدمة",
  "subscriptions.subscribe": "اشتراك",
  "subscriptions.edit": "تعديل",
  "subscriptions.remove": "إلغاء الاشتراك",
  "subscriptions.confirmRemove": "هل تريد التوقف عن متابعة {{name}}؟",

  "type.power": "كهرباء",
  "type.water": "ماء",
  "type.both": "كلاهما",

  "validation.required": "هذا الحقل إلزامي.",
  "validation.phone": "رقم غير صالح.",

  "errors.network": "لا يوجد اتصال. تحقق من الشبكة ثم أعد المحاولة.",
  "errors.unknown": "حدث خطأ. أعد المحاولة.",
  "errors.validation_error": "بعض المعلومات غير صالحة.",
  "errors.not_authenticated": "سجّل الدخول للمتابعة.",
  "errors.token_expired": "انتهت جلستك. سجّل الدخول من جديد.",
  "errors.forbidden": "لا يحق لك القيام بهذا الإجراء.",
  "errors.account_blocked": "حسابك محظور.",
  "errors.not_found": "العنصر غير موجود.",
  "errors.duplicate": "أنت تتابع هذا الحي بالفعل.",
};
