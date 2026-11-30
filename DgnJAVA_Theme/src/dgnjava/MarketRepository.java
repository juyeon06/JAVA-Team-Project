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
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

final class MarketRepository {
    enum Defect {
        SCREEN("액정 파손"), CAMERA("카메라 파손"), SCRATCH("스크래치·찍힘");

        final String label;
        Defect(String label) { this.label = label; }
    }

    record Listing(int id, String title, String model, String storage, String region, long price,
                   String url, ImageIcon photo, String screen, String camera, String scratch,
                   String analysisStatus, String valuationStatus, BigDecimal discount,
                   BigDecimal referencePrice) {

        String status(Defect defect) {
            return switch (defect) {
                case SCREEN -> screen;
                case CAMERA -> camera;
                case SCRATCH -> scratch;
            };
        }
    }

    static List<Listing> load(Path file) throws IOException, SQLException {
        Path path = file.toAbsolutePath().normalize();
        if (!Files.isRegularFile(path)) {
            throw new IOException("DB 파일을 찾을 수 없습니다.\n" + path);
        }

        String sql = """
                SELECT product_id, title, model, option_name, region, price_krw, url, image_blob,
                       screen_status, camera_status, scratch_status, analysis_status,
                       valuation_status, discount_percent, reference_price_krw
                FROM gui_products
                ORDER BY price_krw, product_id
                """;
        List<Listing> listings = new ArrayList<>();
        // mode=ro는 읽기 전용이며, 파일이 없을 때 빈 DB를 생성하지 않습니다.
        String jdbcUrl = "jdbc:sqlite:" + path.toUri().toASCIIString() + "?mode=ro";
        try (var db = DriverManager.getConnection(jdbcUrl);
             var statement = db.prepareStatement(sql);
             var rows = statement.executeQuery()) {
            while (rows.next()) {
                listings.add(new Listing(
                        rows.getInt("product_id"), rows.getString("title"), rows.getString("model"), rows.getString("option_name"),
                        rows.getString("region"), rows.getLong("price_krw"), rows.getString("url"),
                        thumbnail(rows.getBytes("image_blob")), rows.getString("screen_status"),
                        rows.getString("camera_status"), rows.getString("scratch_status"),
                        rows.getString("analysis_status"), rows.getString("valuation_status"),
                        rows.getBigDecimal("discount_percent"), rows.getBigDecimal("reference_price_krw")));
            }
        }
        return List.copyOf(listings);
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
            return null; // 한 장을 읽지 못해도 다른 매물은 표시합니다.
        }
    }
}
