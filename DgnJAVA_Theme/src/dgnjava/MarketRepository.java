package dgnjava;

import javax.imageio.ImageIO;
import javax.imageio.ImageReader;
import javax.imageio.stream.MemoryCacheImageInputStream;
import javax.swing.ImageIcon;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.MathContext;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

final class MarketRepository {
    private static final int DEFAULT_MIN_REFERENCE_COUNT = 3;

    enum Defect {
        SCREEN("액정 파손"), CAMERA("카메라 파손"), SCRATCH("스크래치·찍힘");

        final String label;
        Defect(String label) { this.label = label; }
    }

    record LoadResult(String collectedAtLabel, List<Listing> listings) {}

    record Listing(int id, String title, String model, String storage, String region, long price,
                   String url, ImageIcon photo, String screen, String camera, String scratch,
                   String analysisStatus, int healthyCount, int minimumReferenceCount,
                   BigDecimal referencePrice) {

        BigDecimal discountAmount() {
            if (!"complete".equals(analysisStatus) || price <= 0) return null;
            if ("absent".equals(screen) && "absent".equals(camera) && "absent".equals(scratch)) {
                return BigDecimal.ZERO;
            }
            boolean damaged = "present".equals(screen) || "present".equals(camera) || "present".equals(scratch);
            if (!damaged || healthyCount < minimumReferenceCount || referencePrice == null
                    || referencePrice.signum() <= 0) return null;
            return referencePrice.subtract(BigDecimal.valueOf(price)).max(BigDecimal.ZERO);
        }

        BigDecimal discount() {
            BigDecimal amount = discountAmount();
            if (amount == null || amount.signum() == 0) return amount;
            return amount.movePointRight(2).divide(referencePrice, MathContext.DECIMAL128);
        }

        String status(Defect defect) {
            return switch (defect) {
                case SCREEN -> screen;
                case CAMERA -> camera;
                case SCRATCH -> scratch;
            };
        }
    }

    static LoadResult load(Path file) throws IOException, SQLException {
        Path path = file.toAbsolutePath().normalize();
        if (!Files.isRegularFile(path)) {
            throw new IOException("DB 파일을 찾을 수 없습니다.\n" + path);
        }

        String sql = """
                WITH healthy AS (
                    SELECT model, option_name, COUNT(*) AS healthy_count,
                           CAST(ROUND(AVG(price_krw) / 1000.0) AS INTEGER) * 1000 AS mean_krw
                    FROM gui_products
                    WHERE analysis_status = 'complete' AND price_krw > 0
                      AND screen_status = 'absent' AND camera_status = 'absent' AND scratch_status = 'absent'
                    GROUP BY model, option_name
                )
                SELECT p.product_id, p.title, p.model, p.option_name, p.region, p.price_krw, p.url, p.image_blob,
                       p.screen_status, p.camera_status, p.scratch_status, p.analysis_status,
                       h.healthy_count, h.mean_krw
                FROM gui_products p
                LEFT JOIN healthy h ON h.model = p.model AND h.option_name = p.option_name
                ORDER BY p.price_krw, p.product_id
                """;
        List<Listing> listings = new ArrayList<>();
        String collectedAtLabel = "수집 시각 미확인";
        String jdbcUrl = "jdbc:sqlite:" + path.toUri().toASCIIString() + "?mode=ro";
        try (var db = DriverManager.getConnection(jdbcUrl)) {
            try (var runStmt = db.prepareStatement("SELECT created_at FROM run WHERE id = 1");
                 var runRs = runStmt.executeQuery()) {
                if (runRs.next()) {
                    collectedAtLabel = formatTimestamp(runRs.getString("created_at"));
                }
            } catch (SQLException ignored) {
            }

            try (var statement = db.prepareStatement(sql);
                 var rows = statement.executeQuery()) {
                while (rows.next()) {
                    listings.add(new Listing(
                            rows.getInt("product_id"),
                            rows.getString("title"),
                            rows.getString("model"),
                            rows.getString("option_name"),
                            rows.getString("region"),
                            rows.getLong("price_krw"),
                            rows.getString("url"),
                            thumbnail(rows.getBytes("image_blob")),
                            rows.getString("screen_status"),
                            rows.getString("camera_status"),
                            rows.getString("scratch_status"),
                            rows.getString("analysis_status"),
                            rows.getInt("healthy_count"),
                            DEFAULT_MIN_REFERENCE_COUNT,
                            rows.getBigDecimal("mean_krw")));
                }
            }
        }
        return new LoadResult(collectedAtLabel, List.copyOf(listings));
    }

    private static String formatTimestamp(String iso) {
        if (iso == null || iso.isBlank()) return "수집 시각 미확인";
        try {
            OffsetDateTime odt = OffsetDateTime.parse(iso);
            return odt.atZoneSameInstant(ZoneId.systemDefault())
                    .format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm"));
        } catch (Exception e) {
            return iso;
        }
    }

    private static ImageIcon thumbnail(byte[] jpeg) {
        if (jpeg == null || jpeg.length == 0) return null;
        int edge = 62;
        try (var input = new MemoryCacheImageInputStream(new ByteArrayInputStream(jpeg))) {
            var readers = ImageIO.getImageReaders(input);
            if (!readers.hasNext()) return null;
            ImageReader reader = readers.next();
            try {
                reader.setInput(input, true, true);
                int longest = Math.max(reader.getWidth(0), reader.getHeight(0));
                int step = Math.max(1, longest / (edge * 2));
                var options = reader.getDefaultReadParam();
                options.setSourceSubsampling(step, step, 0, 0);
                BufferedImage sample = reader.read(0, options);
                double scale = (double) edge / Math.max(sample.getWidth(), sample.getHeight());
                int width = Math.max(1, (int) Math.round(sample.getWidth() * scale));
                int height = Math.max(1, (int) Math.round(sample.getHeight() * scale));
                BufferedImage small = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
                Graphics2D pen = small.createGraphics();
                try {
                    pen.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
                    pen.drawImage(sample, 0, 0, width, height, null);
                } finally {
                    pen.dispose();
                }
                return new ImageIcon(small);
            } finally {
                reader.dispose();
            }
        } catch (IOException unreadablePhoto) {
            return null;
        }
    }
}