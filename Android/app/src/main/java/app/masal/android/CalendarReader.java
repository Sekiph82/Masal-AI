package app.masal.android;

import android.content.ContentResolver;
import android.database.Cursor;
import android.provider.CalendarContract;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

/** READ_CALENDAR only: today's instances, title and time, visible calendars. No writes, no logging. */
final class CalendarReader {
    private static final String[] PROJECTION = {
        CalendarContract.Instances.TITLE, CalendarContract.Instances.BEGIN,
        CalendarContract.Instances.END, CalendarContract.Instances.ALL_DAY};

    private CalendarReader() {}

    static String today(ContentResolver resolver, ZoneId zone) {
        LocalDate today = LocalDate.now(zone);
        long[] day = CalendarDay.dayBounds(today, zone);
        // Widen by a day: all-day instances are stored in UTC and are filtered by date below.
        long from = day[0] - 86_400_000L, to = day[1] + 86_400_000L;
        List<CalendarDay.Event> events = new ArrayList<>();
        try (Cursor c = CalendarContract.Instances.query(resolver, PROJECTION, from, to)) {
            if (c == null) return CalendarDay.UNAVAILABLE;
            while (c.moveToNext() && events.size() < 200) {
                String title = c.getString(0);
                long begin = c.getLong(1), end = c.getLong(2);
                boolean allDay = c.getInt(3) != 0;
                if (allDay) {
                    long startDay = Instant.ofEpochMilli(begin).atZone(ZoneOffset.UTC).toLocalDate().toEpochDay();
                    long endDay = Instant.ofEpochMilli(end).atZone(ZoneOffset.UTC).toLocalDate().toEpochDay();
                    events.add(new CalendarDay.Event(title, true, startDay, Math.max(endDay, startDay + 1)));
                } else {
                    events.add(new CalendarDay.Event(title, false, begin, end));
                }
            }
        } catch (SecurityException e) {
            return CalendarDay.DENIED;
        } catch (RuntimeException e) {
            return CalendarDay.UNAVAILABLE;
        }
        return CalendarDay.summary(events, today, zone);
    }
}
