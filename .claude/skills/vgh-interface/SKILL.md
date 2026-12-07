---
name: vgh-interface
description: Design rules for VIBRANIUM GAME HUB pages and components (colours, fonts, zone identity, Kazakh copy, accessibility). Use when adding or changing anything in frontend/src.
---

# Интерфейс

- Негізгі идея: дірілдеген металл пластинадағы Хладни фигуралары (`components/chladni.tsx`). Аймақтың монитор жиілігі өскен сайын (165, 240, 360 Гц) өрнек күрделенеді. Басқа безендіру қоспаңыз.
- Түстер `index.css` токендерінен, аймақ түстері `ZONES` (`lib/format.ts`) арқылы алынады. Күй тек түспен берілмейді, жанында белгі немесе мәтін тұрады.
- Қаріптер: Exo 2 тақырыпқа, Onest мәтінге, Tektur тек латынша логотипке. Tektur кириллицаны қолжазба пішімінде салады.
- Мәтін қазақша, әрекет атауы батырмада да, хабарламада да бірдей. Баға `money()` арқылы, уақыт клуб белдеуінде (Asia/Almaty).
- Дерек тек API-ден (`useApi`, `useAction`). Әр сұраныстың жүктелу, қате және бос күйі болады.
- Баға мен бос орынды сервер шешеді, интерфейс тек алдын ала көрсетеді.
- Тексеру: `npm run lint --prefix frontend`, `npm run build --prefix frontend`, одан кейін 1440 және 375 пиксель енде браузерден қарау.
