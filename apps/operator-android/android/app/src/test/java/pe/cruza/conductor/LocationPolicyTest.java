package pe.cruza.conductor;

import org.junit.Test;
import static org.junit.Assert.*;

public class LocationPolicyTest {
    @Test public void onlyBackgroundDuringSession() {
        assertTrue(LocationPolicy.accepts(false, 100, 101, 200, 5));
        assertFalse(LocationPolicy.accepts(true, 100, 101, 200, 5));
        assertFalse(LocationPolicy.accepts(false, 100, 200, 200, 5));
        assertFalse(LocationPolicy.accepts(false, 200, 101, 200, 5));
    }

    @Test public void rejectBadReadings() {
        assertFalse(LocationPolicy.accepts(false, 1, 80000, 90000, 4));
        assertFalse(LocationPolicy.accepts(false, 100, 101, 200, Float.NaN));
        assertFalse(LocationPolicy.accepts(false, 100, 101, 200, 0));
        assertFalse(LocationPolicy.accepts(false, 100, 101, 200, 10001));
    }
}
