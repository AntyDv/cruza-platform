package pe.cruza.conductor;

import android.content.ComponentName;
import android.content.Context;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class RegistrationTest {
    @Test public void privateLocationService() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        assertEquals("pe.cruza.conductor", context.getPackageName());
        assertFalse(context.getPackageManager()
                .getServiceInfo(new ComponentName(context, ShiftLocation.class), 0).exported);
    }
}
