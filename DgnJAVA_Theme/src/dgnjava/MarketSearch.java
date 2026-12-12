package dgnjava;

import dgnjava.MarketRepository.Defect;
import dgnjava.MarketRepository.Listing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

final class MarketSearch {
    private static final Pattern MODEL = Pattern.compile(
            "(?<![a-z0-9])(?:(?:iphone\\s*)?17(?:\\s*pro(?:\\s*max)?)?|pro(?:\\s*max)?)(?![a-z])");
    private static final Pattern STORAGE = Pattern.compile(
            "(?<![0-9])(?:([0-9]+)\\s*(gb|tb|g|t)(?![a-z])|(256|512|1024)(?![0-9]))");

    private static String normalize(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFKC).toLowerCase(Locale.ROOT)
                .replace("아이폰", "iphone").replace("프맥", "promax")
                .replace("프로", "pro").replace("맥스", "max")
                .replace("기가바이트", "gb").replace("기가", "gb")
                .replace("테라바이트", "tb").replace("테라", "tb").strip();
    }

    record Query(String model, String storage, List<String> words) {
        static Query parse(String input) {
            String remaining = normalize(input);
            String model = "";
            var family = MODEL.matcher(remaining);
            if (family.find()) {
                String name = family.group();
                if (name.contains("max")) model = "iPhone 17 Pro Max";
                else if (name.contains("pro")) model = "iPhone 17 Pro";
                else model = "iPhone 17";
                remaining = family.replaceFirst(" ");
            }

            String storage = "";
            var size = STORAGE.matcher(remaining);
            if (size.find()) {
                if (size.group(3) != null) {
                    storage = size.group(3) + "GB";
                } else {
                    String unit = size.group(2).startsWith("t") ? "TB" : "GB";
                    storage = size.group(1) + unit;
                }
                if (storage.equals("1024GB")) storage = "1TB";
                remaining = size.replaceFirst(" ");
            }
            List<String> words = Arrays.stream(remaining.strip().split("\\s+"))
                    .filter(word -> !word.isEmpty()).toList();
            return new Query(model, storage, words);
        }

        boolean matches(Listing item) {
            if (!model.isEmpty() && !model.equals(item.model())) return false;
            if (!storage.isEmpty() && !storage.equalsIgnoreCase(item.storage())) return false;
            if (words.isEmpty()) return true;
            String text = normalize(item.title() + " " + item.model() + " " + item.storage() + " " + item.region());
            return words.stream().allMatch(text::contains);
        }
    }

    record Average(int present, int priced, BigDecimal percent, BigDecimal amount) {}

    // 비율은 매물별로 계산한 뒤, 카드에 표시할 때 한 번만 반올림합니다.
    static Average average(List<Listing> matches, Defect defect) {
        int present = 0;
        int priced = 0;
        BigDecimal total = BigDecimal.ZERO;
        BigDecimal totalWon = BigDecimal.ZERO;
        for (Listing item : matches) {
            if (!"complete".equals(item.analysisStatus()) || !"present".equals(item.status(defect))) continue;
            present++;
            BigDecimal percent = item.discount();
            BigDecimal amount = item.discountAmount();
            if (percent != null && amount != null) {
                total = total.add(percent);
                totalWon = totalWon.add(amount);
                priced++;
            }
        }
        BigDecimal mean = priced == 0 ? null : total.divide(BigDecimal.valueOf(priced), 2, RoundingMode.HALF_UP);
        BigDecimal amount = priced == 0 ? null
                : totalWon.divide(BigDecimal.valueOf(priced), 0, RoundingMode.HALF_UP);
        return new Average(present, priced, mean, amount);
    }
}