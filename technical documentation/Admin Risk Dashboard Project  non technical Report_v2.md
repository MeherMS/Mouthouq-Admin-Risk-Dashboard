# مشروع منصة إدارة المخاطر: نظرة عامة غير تقنية

*أُعدّت هذه الوثيقة استنادًا إلى وثائق المشروع. جميع البيانات المستخدمة حتى الآن اصطناعية (مولّدة بالحاسوب)، ولا تصف أي نتيجة في هذه الوثيقة عميلًا أو متجرًا أو عملية تسليم حقيقية.*

---

## 1. الملخص

يهدف المشروع إلى بناء أدوات تساعد منصة مدفوعات سعودية على رصد المخاطر قبل أن تتحول إلى خسارة. ويتكون المشروع من جزأين طُوّرا بالتتابع:

- **الإصدار الأول: لوحة مخاطر الإدارة.** نموذج أولي يستخدمه المسؤولون. يمنح كل عميل ومتجر درجة لمخاطر الاحتيال، ويشرح الأسباب الرئيسية، ويسجل كل إجراء يتخذه المسؤول. اكتمل بناء هذا الإصدار، وكانت النسخة التجريبية المشتركة قيد الإعداد وقت آخر تحديث.
- **الإصدار الثاني: رصد مخاطر دورة حياة الصفقة.** إعادة تصميم تركز على دورة حياة الطلب. يتتبع الإصدار كل طلب من الشراء حتى التسليم المؤكد، ويرسل تنبيهات مبكرة إلى الجهة المعنية عندما يُحتمل فشل الصفقة. اكتمل بناء أداة قائمة على القواعد واختبارها على بيانات اصطناعية، وتم اختبار نماذج التعلّم الآلي ولم يُعتمد أيٌّ منها.

ولا يصلح أي من الإصدارين حتى الآن لاتخاذ قرارات تجارية حقيقية، ويجب التحقق منهما على بيانات حقيقية قبل الاستخدام الفعلي.

---

## 2. سبب وجود المشروع

تعمل المنصة كضامن بين العملاء والمتاجر، لذلك تتحمّل الخسارة عندما تفشل صفقة. وتنشأ الخسائر من مصدرين رئيسيين: عملاء ينوون الاحتيال، وصفقات تتعثر في التسليم (تأخير أو فشل أو إرجاع أو نزاع).

لم تكن بيانات حقيقية متاحة في البداية، فبنى الفريق محاكيًا ينشئ مجتمعًا افتراضيًا وسنة كاملة من النشاط، مع أنماط مخاطر معروفة سلفًا. وبهذا يستطيع الفريق اختبار فعالية أساليب الرصد قبل وصول البيانات الحقيقية. وقيد أساسي يترتب على ذلك: المحاكي هو من يحدد النتائج، لذا تُثبت النتائج أن الأساليب تعمل على المحاكي، ولا تُثبت أنها ستعمل في السوق.

---

## 3. الإصدار الأول: لوحة مخاطر الإدارة

### 3.1 ما يستطيع المسؤول فعله

- الاطلاع على كل عميل ومتجر مع درجة لمخاطر الاحتيال، تُصنّف إلى منخفضة أو متوسطة أو مرتفعة.
- معرفة الأسباب الرئيسية وراء الدرجة بلغة واضحة.
- متابعة سجل الدرجات والمعاملات والصفقات والشحنات.
- اتخاذ إجراءات: تجميد الحساب أو فك تجميده للعملاء، والموافقة على المتاجر أو رفضها، ووضع علامة للمراجعة، وإضافة ملاحظات. يتطلب كل إجراء سببًا مكتوبًا وخطوة تأكيد، ويُحفظ في سجل تدقيق.
- يستطيع المشاهدون الاطلاع على كل شيء دون تغيير أي شيء.

### 3.2 مراحل البناء

| المرحلة | ما تم إنجازه | الحالة |
|---|---|---|
| 1. أساس البيانات | تصميم قاعدة البيانات والمحاكي، وإنتاج 10,000 عميل و500 متجر وسنة كاملة من الصفقات والمدفوعات | مكتملة |
| 2. نماذج الدرجات | اختبار درجة احتيال قائمة على القواعد. | مكتملة كخط أساس تجريبي |
| 3. الخدمة الخلفية | بناء طبقة الخدمة التي تعتمد عليها اللوحة، بما فيها الصلاحيات والإجراءات وسجل التدقيق. 34 اختبارًا آليًا. | مكتملة |
| 4. اللوحة | صفحات النظرة العامة والعملاء والمتاجر وسجل الإجراءات | مكتملة |
| 5. النسخة التجريبية | تحسين محرك الدرجات، وإعداد استضافة مجانية، وإضافة رسالة انتظار لبطء بدء الخدمة المجانية | الخدمة الخلفية مستضافة. استضافة اللوحة قيد التنفيذ وقت إعداد تلك الوثيقة. |
| 6. الترقية | إضافة بيانات الشحن. إضافة مفتاح وصول مشترك وإيقاف توثيق الواجهة البرمجية العام. اختبار نماذج التسليم. | مُنجزة محليًا. لم يكتمل رفع المستودع والاستضافة بعد. |

### 3.3 النتائج الرئيسية

- **درجة الاحتيال:** قائمة على قاعدتين بسيطتين، هما أرقام الهاتف المشتركة والإلغاءات المتكررة. النتيجة: 9,379 عميلًا منخفض الدرجة، و601 متوسط، و20 مرتفع. وهذا خط أساس بسيط وليس نموذجًا متعلمًا.
- **الشحنات:** اختُبرت نماذج لنجاح التسليم من المحاولة الأولى، وأسباب الفشل، ومدة التسليم، والإرجاع. ولم يتفوق أي منها على خطوط الأساس البسيطة على هذه البيانات. لذلك تعرض اللوحة التاريخ الفعلي لكل عميل (مثلًا نسبة الشحنات التي نجحت من المحاولة الأولى) بدلًا من التنبؤات. كما أن تقدير مدة التسليم لم يكن أدق من الموعد المعلن.
- **درجات المتاجر:** لم تُبنَ بعد، وتظهر جميع المتاجر بوصف "غير مُقيَّمة".

### 3.4 القيود التي يجب ذكرها في أي عرض

- جميع البيانات اصطناعية، وقواعد المحاكي هي التي تحدد النتائج.
- صلاحيات المسؤول والمشاهد تُحدَّد بإعداد غير موثّق، ويستطيع أي شخص تغييرها. ومفتاح الوصول المشترك يعرّف الفريق ككل، ولا يعرّف الأفراد.
- تُفقد إجراءات المسؤول والملاحظات عند إعادة تشغيل الخدمة المجانية.
- سجل التدقيق غير محمي بعد من التعديل على مستوى قاعدة البيانات.
- لم تُراجع الامتثال لنظام حماية البيانات الشخصية (PDPL) ولا لمتطلبات مؤسسة النقد (SAMA).
- الاستضافة المجانية في منطقة بالولايات المتحدة، وهذا مقبول للبيانات الاصطناعية فقط.
- اختُبرت اللوحة يدويًا، ولم تُختبر آليًا.

---

## 4. الإصدار الثاني: رصد مخاطر دورة حياة الصفقة

### 4.1 سبب التغيير

انتقل التركيز في الإصدار الثاني إلى العمليات: رصد المشكلات عبر دورة الطلب مبكرًا، بحيث تتمكن الجهة المعنية (المتجر أو شركة الشحن أو العميل أو المنصة) من التصرف قبل أن تخسر المنصة أموالًا. ويستمر رصد الاحتيال ضمن الأداة نفسها.

### 4.2 النطاق والمنهجية

- **يتولى فريق البيانات:** تعريفات الأحداث، وتصنيفات الإرجاع والاسترداد، وتقويم أيام العمل، وقواعد المخاطر، والنماذج، ومنطق التنبيهات، واللوحات الداخلية.
- **لا يتولى فريق البيانات:** إرسال الإشعارات، وتطبيقات العملاء والمتاجر والتوصيل، وعمليات التوصيل نفسها. ويرسل فريق المنتج التنبيهات باستخدام قواعد الفريق.
- **المنهجية:** تحديد القواعد، ثم محاكاة البيانات، ثم بناء أداة القواعد، ثم اختبار توقيت كل تنبيه، ثم الانتقال إلى البيانات الحقيقية وإعادة الاختبار.
- **قاعدة في إعداد التقارير:** تُوسم كل نتيجة اصطناعية بأنها "اختبار للمسار". وهي تُثبت أن النظام يعمل، ولا تُثبت أن التنبيهات ستنجح في السوق.

### 4.3 ما تغطيه المحاكاة

- كل صفقة عبارة عن خط زمني من الأحداث عبر ست مراحل: الطلب، والمتجر، والإرسال، والتسليم، والإرجاع، والعميل.
- تتبع القواعد أيام العمل السعودية، وساعات المتاجر، والعطل الرسمية، وساعات رمضان المخفضة، وتوقيت الرياض.
- تضم البيانات المحاكاة 100,000 صفقة، وحوالي 1.5 مليون حدث، و282 متجرًا لبيع السلع المادية.
- تشمل السيناريوهات الصفقات العادية (حوالي 88%)، وتأخير المتاجر، وتأخير شركات الشحن، والمبالغ المستردة، والإلغاءات، والإرجاعات، وأنماط الاحتيال (حوالي 1%).

### 4.4 الحالة حسب المراحل

| المرحلة | الحالة |
|---|---|
| 0. التعريفات | مكتملة جزئيًا. ما زالت الموافقات على أهداف التوقيت وتصنيفات العمليات والمالكين وتقويم العطل معلّقة. |
| 1. أساس البيانات | مُنجزة ومُتحقق منها. نجحت جميع الفحوصات الـ33. |
| 2. أداة القواعد | مُنجزة وتم قياسها. عدة أهداف توقيت غير متحققة أو لم تُختبر بعد. |
| 3. السيناريوهات الموسعة | مُنجزة، ما عدا فحص مشاركة بيانات التواصل، الذي لا يمكن أن يُفعَّل على هذه البيانات. |
| 4. النماذج | اختُبرت نماذج التعلّم ثم أُوقفت. أداة القواعد هي مخرج هذه المرحلة. |
| 5. اللوحات ومراجعة التنبيهات | لم تبدأ. |
| 6. الجاهزية للبيانات الحقيقية | لم تبدأ. تعتمد على اتفاقيات الشركاء. |

### 4.5 ما تراقبه أداة القواعد

تضم الأداة تسع قواعد، تغطي:

- تأخر تسليم متوقع
- توقف الشحنة عن الحركة
- عدم قبول المتجر للطلب في الوقت المحدد
- تأخيرات التغليف والإرسال
- إرجاعات مُحتملة بعد محاولات تسليم فاشلة
- مخاطر المبالغ المستردة
- إساءة استخدام الإلغاء
- مؤشر احتيال قائم على رقم هاتف مشترك

### 4.6 النتائج بلغة مبسطة

- **تنبيه مخاطر الإرجاع:** عندما يُطلق التنبيه، كان صحيحًا في كل حالات الاختبار (دقة 100%)، لكنه يلتقط حوالي نصف حالات الإرجاع فقط (49.5%)، لأنه يعمل على أنماط محددة فقط.
- **تنبيه الشحنة المتوقفة:** يلتقط حوالي 95% من الشحنات التي لم تُحاوَل تسليمها أبدًا. وحوالي 37% من تنبيهاته صحيحة. وينشأ كثير من الإنذارات الخاطئة لأن المحاكي لا يسجل مسح الشحنات في رحلة الإرجاع، وهذه مشكلة في المحاكي وليست دليلًا على ضعف القاعدة.
- **تنبيهات تأخر المتجر:** عندما تُطلق، تكون صحيحة بنسبة تتراوح بين 58% و82%، لكنها تلتقط نسبة صغيرة من التأخيرات المرتبطة بالمتجر (بين 7% و23%)، لأن معظم هذه التأخيرات لا تغطيها هذه القواعد.
- **تنبيه تأخر التسليم:** حوالي 82% من تنبيهاته مرتبطة بتأخير فعلي. لكنه يُطلق قبل الموعد المعلن بحوالي 15 ساعة عمل، بينما الهدف 24 ساعة. ولم يتحقق هذا الهدف.
- **قواعد المبالغ المستردة والإلغاء والاحتيال:** قيست مقابل نتائج بديلة وليس نتائج أعمال مؤكدة، لذلك تُعد مؤشرات فقط. قاعدة إساءة الإلغاء دقيقة (73%) لكنها تفوت من يسيئون الاستخدام لأول مرة. ومؤشر الاحتيال القائم على الهاتف المشترك ضعيف (دقة حوالي 6%)، لأن كثيرًا من الأسر تشترك في الهواتف بشكل مشروع.

### 4.7 نتيجة نماذج التعلّم: الاستنتاج السلبي

اختبر الفريق ما إذا كان نموذج متعلّم يستطيع التنبؤ بالتأخير عند أربع نقاط في الطلب.

عند نقطة تسليم الشحنة لشركة الشحن، بدا أداء النموذج قويًا (درجة ترتيب 0.77). لكن الفحص الأدق أظهر أن هذا الأداء ناتج عن طريقة تحديد المحاكي لمواعيد الوعد ومدد النقل العشوائية، وليس عن سلوك المتاجر أو شركات الشحن الفعلي. وأظهرت النقاط المبكرة إشارة ضعيفة (حوالي 0.57 إلى 0.59)، وهي أيضًا ناتجة عن طول المسار، وهو أثر آخر من المحاكي.

**القرار:** عدم اعتماد نماذج التأخير المتعلّمة. الاحتفاظ بأداة القواعد. ومراجعة النماذج المتعلّمة فقط عند توفر بيانات حقيقية من شركات الشحن والمتاجر.

### 4.8 تحذيرات بشأن الإصدار الثاني

- قواعد المحاكي الخاصة بمواعيد الوعد والنقل والمسح هي التي تحدد النتائج.
- سيناريوهان للاحتيال صغيران (78 و93 صفقة)، لذلك نتائجهما منخفضة الثقة.
- عدة إعدادات مُعلَّمة كـ"مقترحة" وتنتظر تأكيد الفريق، مثل مهلة المعالجة، ومهلة السماح، ورسوم الإلغاء، وفترة المسح، وأوزان السيناريوهات.
- يجب التحقق من تواريخ عيد الفطر وعيد الأضحى لعامي 2026 و2027 بمقارنتها بالإعلانات الرسمية.
- معظم الأرقام المعلنة مأخوذة من نسخة أقدم من البيانات (v10)، ويجب تحديثها على أحدث نسخة (v11) قبل أن يعتمد عليها الفريق.

---

## 5. أين نقف اليوم

| المجال | الحالة |
|---|---|
| لوحة الإصدار الأول (محليًا) | مبنية ومُختبرة. جميع الصفحات مُراجعة يدويًا. |
| النسخة التجريبية المستضافة للإصدار الأول | الخدمة الخلفية مستضافة على خدمات مجانية في مرحلة سابقة. تشير آخر الوثائق إلى أن رفع المستودع والاستضافة ما زالا قيد التنفيذ. **الحالة الحالية تحتاج إلى تأكيد.** |
| مفتاح الوصول المشترك للإصدار الأول | مُنجز. يحتاج إلى تأكيد على النظام المستضاف. |
| أداة القواعد للإصدار الثاني | مبنية ومُقاسة على بيانات اصطناعية. |
| نماذج التعلّم للإصدار الثاني | اختُبرت ولم تُعتمد. |
| لوحات الإصدار الثاني | لم تبدأ. |
| البيانات الحقيقية | لم تُستلم بعد. لم تبدأ أعمال الشركاء (شركات التوصيل، وسلة، وزد، وسمة). |

---

## 6. أبرز القرارات المتخذة

- عرض التاريخ الفعلي وليس التنبؤات لنجاح التسليم وأسباب الفشل والإرجاع.
- تأجيل درجات مخاطر المتاجر.
- استخدام قواعد واضحة بدلًا من النماذج المتعلمة لتنبيهات التسليم.
- وسم كل نتيجة اصطناعية بأنها "اختبار للمسار".
- استخدام مفتاح وصول مشترك واحد، مع إيقاف توثيق الواجهة البرمجية العام.

---

## 7. المخاطر والقيود

- **النتائج تصف المحاكي**، وليس العملاء أو المتاجر الحقيقية.
- **الأمان:** صلاحيات المسؤولين غير موثّقة، ومفتاح الوصول مشترك، والنظام مستضاف بشكل عام على خطة مجانية. لا ينبغي استخدامه إلا من قبل أشخاص موثوقين.
- **الامتثال:** لم تُراجَع متطلبات نظام حماية البيانات الشخصية ومؤسسة النقد. ويجب حسم مكان تخزين البيانات داخل المملكة قبل الإنتاج.
- **الدقة:** قواعد الاحتيال بسيطة، ومخرجات الشحنات تعرض تاريخًا فعليًا وليس تنبؤات مُتحقَّقًا منها.
- **الاعتماد على الشركاء:** ستكون التنبيهات أضعف دون بيانات شركات الشحن والمتاجر، لذلك يُعد الربط مع شركات الشحن معلمًا أساسيًا.
- **تغيير السلوك:** قد يغيّر العملاء الذين يتلقون التنبيهات تصرفاتهم، مما يؤثر على النتائج.

---

## 8. الخطوات المقترحة التالية

1. تأكيد الحالة الحالية للاستضافة، وتنظيم عرض للفريق مع سيناريو يوضح أن جميع البيانات اصطناعية، وأن الدرجات لأغراض العرض فقط، وأن تبديل الصلاحيات شكلي، وأن الفريق يشارك مفتاحًا واحدًا.
2. إنهاء موافقات مرحلة التعريفات في الإصدار الثاني، لأن جميع المراحل اللاحقة تعتمد عليها.
3. تحديث نتائج الإصدار الثاني على أحدث البيانات والتأكد من الأرقام.
4. بدء النقاشات مع الشركاء، وأولها شركات التوصيل لأنها تقدم أكثر البيانات قيمة.
5. التخطيط للوحات الإصدار الثاني بعد اعتماد القواعد.

---

## 9. مسرد المصطلحات

- **البيانات الاصطناعية:** بيانات مُحاكاة تُنشأ ببرنامج، وتُستخدم لأن البيانات الحقيقية غير متاحة بعد.
- **مخاطر الاحتيال:** احتمال أن ينوي العميل خداع المنصة منذ البداية.
- **الضامن:** الطرف الذي يتحمل الخسارة عند فشل الصفقة.
- **أداة القواعد:** مجموعة من الشروط الواضحة المكتوبة التي تُطلق التنبيهات.
- **الإرجاع إلى المصدر:** شحنة تعود إلى المتجر بدلًا من أن تصل إلى العميل.
- **اختبار المسار:** فحص يتأكد من أن النظام يعمل كما صُمم، وليس دليلًا على الأداء في الواقع.
- **سجل التدقيق:** سجل يوثق من فعل ماذا ومتى.

---
---

# Risk Platform Project: Non-Technical Overview

*Based on the project documents. All data used so far is synthetic (computer-generated). No result in this document describes a real customer, store, or delivery.*

---

## 1. Summary

The project builds tools that help a Saudi payment platform spot risk before it becomes a loss. It has two parts, built in sequence:

- **Version 1: Admin Risk Dashboard.** A prototype for admins. It gives each customer and store a fraud score, explains the main reasons, and records every admin action. The build is complete. The shared demo was being set up at the last update.
- **Version 2: Deal Lifecycle Risk Detection.** A redesign focused on the order lifecycle. It follows each order from purchase to confirmed delivery and warns the right party early when a deal is likely to fail. A rules-based detector is built and tested on synthetic data. Learned models were tested and not adopted.

Neither version is ready for real business decisions. Both must be validated on real data before production use.

---

## 2. Why the Project Exists

The platform acts as guarantor between customers and stores, so it carries the loss when a deal fails. Losses come from two main sources: customers who intend to cheat, and deals that go wrong in delivery (late, failed, returned, or disputed).

No real data was available at the start, so the team built a simulator. It creates a fictional population and a year of activity with known risk patterns. This lets the team check whether detection methods work before real data arrives. The main limit follows from this: the simulator decides the answers, so results show that the methods work on the simulator, not that they will work in the market.

---

## 3. Version 1: Admin Risk Dashboard

### 3.1 What an admin can do

- See each customer and store with a fraud score, shown as Low, Medium, or High.
- See the main reasons behind the score in plain language.
- Review score history, transactions, deals, and shipments.
- Take actions: freeze or unfreeze customers, approve or reject stores, flag records for review, and add notes. Each action needs a written reason and a confirmation step, and is saved to an audit trail.
- Viewers can look at everything but cannot change anything.

### 3.2 How it was built

| Phase | What was done | Status |
|---|---|---|
| 1. Data foundation | Designed the database and the simulator. Produced 10,000 customers, 500 stores, and one year of deals and payments. | Complete |
| 2. Scoring models | Tested a rule-based fraud score. | Complete as a prototype baseline |
| 3. Backend service | Built the layer the dashboard uses, with admin permissions, actions, and an audit trail. 34 automated tests. | Complete |
| 4. Dashboard | Overview, customer, store, and action log pages. | Complete |
| 5. Demo deployment | Improved the scoring engine, set up free online hosting, and added a wait message for the hosting's slow start. | Backend hosted. Dashboard hosting in progress at the time of that document. |
| 6. Upgrade | Added shipment data. Added a shared access key and turned off the public API documentation. Tested delivery models. | Built locally. Repository push and hosting still in progress. |

### 3.3 Key results

- **Fraud score:** based on two simple rules, shared phone numbers and repeated cancellations. Result: 9,379 customers Low, 601 Medium, and 20 High. This is a basic baseline, not a learned model.
- **Shipments:** the team tested models for delivery success, failure reasons, delivery time, and returns. None beat simple baselines on this data. The dashboard therefore shows observed history for each customer (for example, the share of first-attempt deliveries that succeeded) rather than predictions. The delivery time estimate was no more accurate than the promised date.
- **Store risk scores:** not built yet. All stores show as "Unscored."

### 3.4 Limits to state in any demo

- All data is synthetic, and the simulator's rules shape every result.
- Admin roles are set by an identity setting that is not verified. Anyone can switch roles. The shared key identifies the team, not individuals.
- Admin actions and notes reset when the free hosting service restarts.
- The audit log is not yet protected against edits at the database level.
- Compliance with Saudi data protection law (PDPL) and banking sector rules (SAMA) has not been reviewed.
- The free hosting is in a US region, which is acceptable only for synthetic data.
- The dashboard was checked by hand, not by automated tests.

---

## 4. Version 2: Deal Lifecycle Risk Detection

### 4.1 Why it changed

Version 2 moved the focus to operations: find problems across the order lifecycle early enough for the right party (store, carrier, customer, or the platform) to act before the platform loses money. Fraud detection continues inside the same detector.

### 4.2 Scope and approach

- **The data team owns:** the event definitions, the return and refund categories, the business-day calendar, the risk rules, the models, the warning logic, and internal dashboards.
- **The data team does not own:** sending notifications, the customer, store, and delivery apps, or delivery operations. The product team sends warnings using the team's rules.
- **Approach:** define the rules, simulate the data, build the rules detector, test each warning's timing, then switch to real data and retest.
- **Rule for reporting:** every synthetic result is labeled a "pipeline test." It shows the system works. It does not prove the warnings work in the market.

### 4.3 What the simulation covers

- Each deal is a timeline of events across six stages: order, store, dispatch, delivery, return, and customer.
- Business rules follow Saudi working days, store hours, public holidays, shorter Ramadan hours, and Riyadh time.
- The simulated dataset has 100,000 deals, about 1.5 million events, and 282 stores that sell physical goods.
- Scenarios include normal deals (about 88%), store delays, carrier delays, refunds, cancellations, returns, and fraud patterns (about 1%).

### 4.4 Status by phase

| Phase | Status |
|---|---|
| 0. Definitions | Partly complete. Sign-offs on timing targets, operations categories, owners, and the holiday calendar are still pending. |
| 1. Data foundation | Built and validated. All 33 checks pass. |
| 2. Rules detector | Built and measured. Several timing targets are not met or not yet tested. |
| 3. Extended scenarios | Built, except the shared-contact check, which cannot trigger on this data. |
| 4. Models | Learned models were tested and stopped. The rules detector is the Phase 4 deliverable. |
| 5. Dashboards and warning review | Not started. |
| 6. Real-data readiness | Not started. Depends on partner agreements. |

### 4.5 What the rules detector watches for

The detector has nine rules. They cover:

- A delivery likely to be late
- A parcel that has stopped moving
- A store that has not accepted an order in time
- Packing and dispatch delays
- Returns likely to follow failed delivery attempts
- Refund risk
- Cancellation abuse
- A shared-phone fraud signal

### 4.6 Results in plain language

- **Return-risk warning:** when it fires, it has been right every time in testing (100% precision), but it catches only about half of returns (49.5%), because it fires only on certain patterns.
- **Stuck-parcel warning:** catches about 95% of parcels that are never attempted. About 37% of its alerts are correct. Many false alarms come from the simulator not recording scans on return trips, which is a simulator issue, not a proven rule weakness.
- **Store-delay warnings:** when they fire, they are right 58% to 82% of the time. They catch only 7% to 23% of store-caused delays, because most store delays are not covered by these rules.
- **Delivery-delay warning:** about 82% of its alerts are linked to real lateness. However, it fires about 15 business hours before the promise, against a target of 24 hours. This target is not met.
- **Refund, cancellation, and fraud rules:** measured against proxy outcomes, not confirmed business outcomes, so results are indicative only. The cancellation-abuse rule is precise (73%) but misses first-time abusers. The shared-phone fraud rule is weak (about 6% precise), because many households legitimately share phones.

### 4.7 The learned-model finding

The team tested whether a learned model could predict late delivery at four checkpoints in the order.

At the checkpoint when the parcel is handed to the carrier, the model looked strong (ranking score 0.77). A closer look showed that this came from how the simulator sets promise dates and random transit times, not from how stores or carriers actually behave. Earlier checkpoints showed a weak signal (about 0.57 to 0.59), which also came from route length, another simulator effect.

**Decision:** do not adopt learned lateness models. Keep the rules detector. Revisit learned models only with real carrier and store data.

### 4.8 Caveats for version 2

- The simulator's rules for promise dates, transit, and scans decide the answers.
- Two fraud scenarios are small (78 and 93 deals), so their results are low-confidence.
- Several settings are marked "proposed" and await team confirmation: processing allowance, grace period, cancellation fees, scan interval, and scenario weights.
- The Eid dates for 2026 and 2027 must be checked against official announcements.
- Most reported figures come from an earlier dataset version (v10). They must be refreshed on the latest version (v11) before the team relies on them.

---

## 5. Where We Stand Today

| Area | Status |
|---|---|
| Version 1 dashboard (local) | Built and tested. All pages checked by hand. |
| Version 1 hosted demo | Backend hosted on free services in an earlier phase. Latest documents say repository push and hosting are still in progress. **Current state needs confirmation.** |
| Version 1 shared access key | Built. Needs confirmation on the hosted system. |
| Version 2 rules detector | Built and measured on synthetic data. |
| Version 2 learned models | Tested and not adopted. |
| Version 2 dashboards | Not started. |
| Real data | None received. Partner work (delivery companies, Salla, Zid, SIMAH) has not started. |

---

## 6. Key Decisions Made

- Show observed history, not predictions, for delivery success, failure reasons, and returns.
- Defer store risk scores.
- Use transparent rules rather than learned models for delivery warnings.
- Label every synthetic result as a pipeline test.
- Use one shared access key, with public API documentation turned off.

---

## 7. Risks and Limitations

- **Results describe the simulator,** not real customers or stores.
- **Security:** admin roles are not verified, the access key is shared, and the system is hosted publicly on a free plan. It should not be used beyond trusted people.
- **Compliance:** PDPL and SAMA requirements have not been reviewed. Data residency in Saudi Arabia must be settled before production.
- **Accuracy:** the fraud rules are basic, and the shipment outputs show history rather than validated predictions.
- **Dependence on partners:** the warnings will be weaker without carrier and store data. Carrier integration is therefore a key milestone.
- **Behavior change:** customers who receive warnings may change how they act, which will affect the results.

---

## 8. Recommended Next Steps

1. Confirm the current hosting state and run the team demo with a script that states clearly that all data is synthetic, the scores are for demonstration, the admin switch is cosmetic, and the team shares one key.
2. Settle the Version 2 Phase 0 sign-offs, since every later phase depends on them.
3. Refresh the Version 2 results on the latest dataset and confirm the figures.
4. Start partner discussions, beginning with delivery companies, which provide the most valuable data.
5. Plan the Version 2 dashboards once the rules are signed off.

---

## 9. Glossary

- **Synthetic data:** simulated data created by a program, used because real data is not yet available.
- **Fraud risk:** the chance that a customer plans to cheat the platform from the start.
- **Guarantor:** the party that covers the loss when a deal fails.
- **Rules detector:** a set of clear, written conditions that trigger warnings.
- **RTO (return to origin):** a parcel that goes back to the store instead of reaching the customer.
- **Pipeline test:** a check that the system works as designed, not proof of real-world performance.
- **Audit trail:** a record of who did what and when.