package JAVATEAM;

import javax.swing.*;
import java.awt.*;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.List;

public class Filter extends JFrame {

    public static final String DAANGN = "당근마켓";
    

    private static final Path FILE = Paths.get("filter.dat");

    private final JCheckBox daangn = new JCheckBox(DAANGN);
    

    public Filter() {
        super("플랫폼 선택");

        setDefaultCloseOperation(DISPOSE_ON_CLOSE);

        List<String> sel = loadSelected();

        daangn.setSelected(sel.contains(DAANGN));
      

        JPanel boxes = new JPanel(new FlowLayout(FlowLayout.LEFT, 12, 14));

        boxes.add(new JLabel("검색 대상 플랫폼:"));
        boxes.add(daangn);
       

        JButton save = new JButton("저장");
        JButton cancel = new JButton("취소");

        save.addActionListener(e -> {
            List<String> list = selected();

            if (list.isEmpty()) {
                JOptionPane.showMessageDialog(
                        this,
                        "플랫폼을 1개 이상 선택하세요.",
                        "입력 오류",
                        JOptionPane.WARNING_MESSAGE
                );
                return;
            }

            save(list);
            dispose();
        });

        cancel.addActionListener(e -> dispose());

        JPanel btns = new JPanel(new FlowLayout(FlowLayout.RIGHT));
        btns.add(save);
        btns.add(cancel);

        setLayout(new BorderLayout());

        add(boxes, BorderLayout.CENTER);
        add(btns, BorderLayout.SOUTH);

        setSize(420, 140);
        setLocationRelativeTo(null);
    }

    private List<String> selected() {
        List<String> list = new ArrayList<>();

        if (daangn.isSelected()) {
            list.add(DAANGN);
        }

      

        return list;
    }

    public static List<String> loadSelected() {
        List<String> list = new ArrayList<>();

        try {
            if (Files.exists(FILE)) {
                for (String s : Files.readAllLines(FILE, StandardCharsets.UTF_8)) {
                    if (s.equals(DAANGN)) {
                        list.add(s);
                    }
                }
            }
        } catch (IOException ignore) {
        }

        if (list.isEmpty()) {
            list.add(DAANGN);
            
        }

        return list;
    }

    private static void save(List<String> list) {
        try {
            Files.write(FILE, list, StandardCharsets.UTF_8);
        } catch (IOException ignore) {
        }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() ->
                new Filter().setVisible(true)
        );
    }
}
