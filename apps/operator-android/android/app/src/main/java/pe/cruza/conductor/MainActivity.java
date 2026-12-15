package pe.cruza.conductor;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override public void onCreate(android.os.Bundle state) {
        registerPlugin(FieldTracking.class);
        super.onCreate(state);
    }
}
