package app.masal.android;
import org.junit.Test;
import static org.junit.Assert.*;

public final class ReplyGenerationTest {
    @Test public void newTurnAndPauseInvalidateOlderReplyAndAction() {
        ReplyGeneration generation = new ReplyGeneration();
        long slow = generation.next();
        long retry = generation.next();
        assertFalse(generation.owns(slow));
        assertTrue(generation.owns(retry));
        generation.cancel();
        assertFalse(generation.owns(retry));
        long resumed = generation.next();
        assertTrue(generation.owns(resumed));
        assertFalse(generation.owns(slow));
    }
}
