package JAVATEAM;
import javax.swing.*;
import java.awt.FlowLayout;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * RESULT_SORT (P2, 필수): 목록 정렬 및 필터
 *  - 가격 오름차순 / 내림차순 / 최신등록순
 *  - 특정 가격대 범위(Min ~ Max) 필터
 */
public class resultsort extends JPanel {
    private final JComboBox<String> mode =
            new JComboBox<>(new String[]{"가격 낮은순", "가격 높은순", "최신등록순"});
    private final JTextField minField = new JTextField(8);
    private final JTextField maxField = new JTextField(8);

    public resultsort(Runnable onChange) {
        setLayout(new FlowLayout(FlowLayout.LEFT));
        JButton apply = new JButton("적용");
        JButton reset = new JButton("초기화");
        add(new JLabel("정렬:"));
        add(mode);
        add(new JLabel("  가격 범위:"));
        add(minField);
        add(new JLabel("~"));
        add(maxField);
        add(new JLabel("원"));
        add(apply);
        add(reset);

        mode.addActionListener(e -> onChange.run());
        apply.addActionListener(e -> onChange.run());
        reset.addActionListener(e -> { minField.setText(""); maxField.setText(""); onChange.run(); });
    }

    /** 가격 범위로 거르고 선택한 기준으로 정렬한 새 목록을 돌려준다. 입력이 잘못되면 IllegalArgumentException */
    public List<product> apply(List<product> in) {
        Integer min = parse(minField.getText(), "최소 가격");
        Integer max = parse(maxField.getText(), "최대 가격");
        if (min != null && max != null && min > max)
            throw new IllegalArgumentException("최소 가격이 최대 가격보다 클 수 없습니다.");

        List<product> out = new ArrayList<>();
        for (product p : in) {
            if (min != null && p.price() < min) continue;
            if (max != null && p.price() > max) continue;
            out.add(p);
        }
        switch (mode.getSelectedIndex()) {
            case 1 -> out.sort(Comparator.comparingInt(product::price).reversed());
            case 2 -> out.sort(Comparator.comparingLong(product::time).reversed()); // 등록일 없는(0) 매물은 맨 뒤
            default -> out.sort(Comparator.comparingInt(product::price));
        }
        return out;
    }

    private static Integer parse(String s, String label) {
        s = s.replace(",", "").replace("원", "").trim();
        if (s.isEmpty()) return null;
        try {
            int v = Integer.parseInt(s);
            if (v < 0) throw new NumberFormatException();
            return v;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(label + "은(는) 0 이상의 숫자로 입력하세요.");
        }
    }
}
