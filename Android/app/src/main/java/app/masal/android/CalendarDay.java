package app.masal.android;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Pure "today in my calendar" contract (no Android types, testable on a JVM).
 * Mirrors Shared/MasalLocalCalendar.swift and Tools/Tests/calendar_cases.json.
 * Only title and time are used; nothing here leaves the phone.
 */
final class CalendarDay {
    static final String DISABLED = "Takvim okuma kapalı. MASAL ayarlarından açabilirsin.";
    static final String DENIED = "Takvim izni verilmedi. Telefon ayarlarından MASAL'a takvim izni verebilirsin.";
    static final String UNAVAILABLE = "Takvime şu an ulaşılamadı.";
    private static final int MAX_SPOKEN = 5;
    private static final int MAX_TITLE = 60;
    private static final Set<String> REQUESTS = new HashSet<>(Arrays.asList(
        "bugun takvimimde ne var", "bugun takvimde ne var", "takvimimde bugun ne var",
        "bugun takvimimde neler var", "bugunku takvimim", "bugunku takvimimi oku",
        "bugun takvimimi oku", "takvimimi oku", "bugun ne randevum var"));
    private static final Locale TR = new Locale("tr", "TR");

    /** Timed events use epoch milliseconds; all-day events use epoch days [start, end). */
    static final class Event {
        final String title;
        final boolean allDay;
        final long start, end;
        Event(String title, boolean allDay, long start, long end) {
            this.title = title; this.allDay = allDay; this.start = start; this.end = end;
        }
    }

    private CalendarDay() {}

    static String fold(String utterance) {
        String s = utterance.toLowerCase(TR);
        StringBuilder out = new StringBuilder(s.length());
        for (char c : s.toCharArray()) {
            switch (c) {
                case 'ç': c = 'c'; break; case 'ğ': c = 'g'; break; case 'ı': c = 'i'; break;
                case 'ö': c = 'o'; break; case 'ş': c = 's'; break; case 'ü': c = 'u'; break;
                case 'â': c = 'a'; break; case 'î': c = 'i'; break; case 'û': c = 'u'; break;
                default: break;
            }
            out.append((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ? c : ' ');
        }
        return String.join(" ", out.toString().trim().split(" +"));
    }

    static boolean isRequest(String utterance) {
        return utterance != null && REQUESTS.contains(fold(utterance));
    }

    /** Local calendar day [00:00, next 00:00) in zone; DST days are not 24 hours. */
    static long[] dayBounds(LocalDate today, ZoneId zone) {
        return new long[]{today.atStartOfDay(zone).toInstant().toEpochMilli(),
                          today.plusDays(1).atStartOfDay(zone).toInstant().toEpochMilli()};
    }

    static String summary(List<Event> events, LocalDate today, ZoneId zone) {
        long[] day = dayBounds(today, zone);
        long epochDay = today.toEpochDay();
        List<Event> chosen = new ArrayList<>();
        for (Event e : events) {
            boolean overlaps = e.allDay ? e.start <= epochDay && epochDay < e.end
                                        : e.end > day[0] && e.start < day[1];
            if (overlaps) chosen.add(e);
        }
        if (chosen.isEmpty()) return "Bugün takviminde etkinlik yok.";
        chosen.sort(Comparator.comparing((Event e) -> !e.allDay).thenComparingLong(e -> e.allDay ? 0 : e.start));
        StringBuilder out = new StringBuilder("Bugün " + chosen.size() + " etkinlik var.");
        for (int i = 0; i < Math.min(MAX_SPOKEN, chosen.size()); i++) {
            Event e = chosen.get(i);
            String title = title(e.title);
            if (e.allDay) out.append(" Tüm gün: ").append(title).append('.');
            else if (e.start < day[0]) out.append(" Dünden devam eden: ").append(title).append('.');
            else {
                ZonedDateTime t = Instant.ofEpochMilli(e.start).atZone(zone);
                out.append(String.format(Locale.ROOT, " Saat %d.%02d: ", t.getHour(), t.getMinute()))
                   .append(title).append('.');
            }
        }
        if (chosen.size() > MAX_SPOKEN) out.append(' ').append(chosen.size() - MAX_SPOKEN).append(" etkinlik daha var.");
        return out.toString();
    }

    static String title(String raw) {
        String t = raw == null ? "" : String.join(" ", raw.trim().split("\\s+")).trim();
        if (t.length() > MAX_TITLE) {
            // Keep whole words: a word ending exactly at the limit stays.
            int cut = t.substring(0, MAX_TITLE + 1).lastIndexOf(' ');
            t = cut > 0 ? t.substring(0, cut) : t.substring(0, MAX_TITLE);
        }
        t = t.replaceAll("[\\s.,;:!?]+$", "");
        return t.isEmpty() ? "Başlıksız etkinlik" : t;
    }
}
