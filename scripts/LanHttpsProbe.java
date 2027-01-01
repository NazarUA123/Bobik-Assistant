import java.io.FileInputStream;
import java.net.URL;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

/** Independent Android network client. Trusts only the supplied public LAN cert. */
public class LanHttpsProbe {
    public static void main(String[] args) throws Exception {
        KeyStore trust = KeyStore.getInstance(KeyStore.getDefaultType());
        trust.load(null, null);
        try (FileInputStream input = new FileInputStream(args[0])) {
            trust.setCertificateEntry("BOBIK", CertificateFactory.getInstance("X.509").generateCertificate(input));
        }
        TrustManagerFactory factory = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        factory.init(trust);
        SSLContext tls = SSLContext.getInstance("TLSv1.2");
        tls.init(null, factory.getTrustManagers(), null);
        for (String route : new String[]{"/", "/api/web/session", "/api/settings"}) {
            HttpsURLConnection c = (HttpsURLConnection)new URL(args[1] + route).openConnection();
            c.setSSLSocketFactory(tls.getSocketFactory());
            c.setConnectTimeout(5000); c.setReadTimeout(5000);
            try {
                int status = c.getResponseCode();
                System.out.println(route + " " + status + " TLS " + c.getCipherSuite());
                if (status != (route.equals("/") ? 200 : route.equals("/api/settings") ? 403 : 401))
                    throw new IllegalStateException("Unexpected HTTP response");
            } finally { c.disconnect(); }
        }
    }
}
