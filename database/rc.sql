-- Active: 1792108577691@@127.0.0.1@3307@mysql
DROP DATABASE IF EXISTS rc;
CREATE DATABASE rc CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE rc;

CREATE TABLE usuarios(
    id INT PRIMARY KEY AUTO_INCREMENT,
    nombre VARCHAR(50) NOT NULL,
    usuario VARCHAR(50) NOT NULL,
    correo VARCHAR(100) NOT NULL,
    password VARCHAR(255) NOT NULL,
    rol ENUM('admin','docente'),
    estado TINYINT NOT NULL DEFAULT 1,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE docentes(
    iddocente INT PRIMARY KEY AUTO_INCREMENT,
    idusuario INT NOT NULL,
    nombres VARCHAR(50) NOT NULL,
    apellidos VARCHAR(50) NOT NULL,
    telefono VARCHAR(9) NOT NULL,
    dui VARCHAR(10) NOT NULL,
    estado INT DEFAULT 1,
    FOREIGN KEY (idusuario) REFERENCES usuarios(id)
);

CREATE TABLE computos(
    idcomputo INT PRIMARY KEY AUTO_INCREMENT,
    codigo VARCHAR(10),
    nombre VARCHAR(25),
    descripcion TEXT,
    estado INT
);

CREATE TABLE reservas(
    idreserva INT PRIMARY KEY AUTO_INCREMENT,
    iddocente INT,
    idcomputo INT,
    fecha_inicio DATE,
    hora_inicio TIME NOT NULL DEFAULT '00:00:00',
    fecha_fin DATE,
    hora_fin TIME NOT NULL DEFAULT '23:59:00',
    estado INT
);

-- =============================================
-- INSERTAR USUARIOS (Admin + 4 Docentes)
-- =============================================
INSERT INTO usuarios(nombre, usuario, correo, password, rol, estado) VALUES
('Admin', 'admin', 'admin@gmail.com', 'scrypt:32768:8:1$JeTVXwhIVljtnaV3$7a0ae601275994b58652d8f7a3a562c8b2dd5f7171ba24847fe462ce799110f315a1d75b8f11995d0459901ed1470cc10be8e27e6becd734e02754c8224c7698', 'admin', 1),
('Carlos Alberto Pérez', '01234567-8', 'carlos@gmail.com', 'scrypt:32768:8:1$JeTVXwhIVljtnaV3$7a0ae601275994b58652d8f7a3a562c8b2dd5f7171ba24847fe462ce799110f315a1d75b8f11995d0459901ed1470cc10be8e27e6becd734e02754c8224c7698', 'docente', 1),
('María Fernanda López', '02345678-9', 'maria@gmail.com', 'scrypt:32768:8:1$JeTVXwhIVljtnaV3$7a0ae601275994b58652d8f7a3a562c8b2dd5f7171ba24847fe462ce799110f315a1d75b8f11995d0459901ed1470cc10be8e27e6becd734e02754c8224c7698', 'docente', 1),
('José Manuel Rodríguez', '03456789-0', 'jose@gmail.com', 'scrypt:32768:8:1$JeTVXwhIVljtnaV3$7a0ae601275994b58652d8f7a3a562c8b2dd5f7171ba24847fe462ce799110f315a1d75b8f11995d0459901ed1470cc10be8e27e6becd734e02754c8224c7698', 'docente', 1),
('Ana Patricia Martínez', '04567890-1', 'ana@gmail.com', 'scrypt:32768:8:1$JeTVXwhIVljtnaV3$7a0ae601275994b58652d8f7a3a562c8b2dd5f7171ba24847fe462ce799110f315a1d75b8f11995d0459901ed1470cc10be8e27e6becd734e02754c8224c7698', 'docente', 1);

-- =============================================
-- INSERTAR 4 DOCENTES (Genera iddocente 1, 2, 3 y 4)
-- =============================================
INSERT INTO docentes (idusuario, nombres, apellidos, telefono, dui, estado)
SELECT id, 'Carlos Alberto', 'Pérez', '7123-4567', '01234567-8', 1 FROM usuarios WHERE usuario = '01234567-8';
INSERT INTO docentes (idusuario, nombres, apellidos, telefono, dui, estado)
SELECT id, 'María Fernanda', 'López', '7234-5678', '02345678-9', 1 FROM usuarios WHERE usuario = '02345678-9';
INSERT INTO docentes (idusuario, nombres, apellidos, telefono, dui, estado)
SELECT id, 'José Manuel', 'Rodríguez', '7345-6789', '03456789-0', 1 FROM usuarios WHERE usuario = '03456789-0';
INSERT INTO docentes (idusuario, nombres, apellidos, telefono, dui, estado)
SELECT id, 'Ana Patricia', 'Martínez', '7456-7890', '04567890-1', 1 FROM usuarios WHERE usuario = '04567890-1';

-- =============================================
-- INSERTAR 12 CÓMPUTOS (Genera idcomputo 1 al 12)
-- =============================================
INSERT INTO computos (codigo, nombre, descripcion, estado) VALUES
('COMP-001', 'Computadora 01', 'Equipo de escritorio para prácticas de programación orientada a objetos.', 1),
('COMP-002', 'Computadora 02', 'Equipo de escritorio para desarrollo de aplicaciones.', 1),
('COMP-003', 'Computadora 03', 'Equipo de cómputo para prácticas de Java y Python.', 1),
('COMP-004', 'Computadora 04', 'Equipo de escritorio para programación.', 1),
('COMP-005', 'Computadora 05', 'Equipo para prácticas de laboratorio de informática.', 1),
('COMP-006', 'Computadora 06', 'Equipo de escritorio para desarrollo de software.', 1),
('COMP-007', 'Computadora 07', 'Equipo para ejercicios de programación orientada a objetos.', 1),
('COMP-008', 'Computadora 08', 'Equipo de escritorio para estudiantes de POO.', 1),
('COMP-009', 'Computadora 09', 'Equipo para prácticas de bases de datos.', 1),
('COMP-010', 'Computadora 10', 'Equipo de laboratorio para desarrollo de proyectos.', 1),
('COMP-011', 'Computadora 11', 'Equipo de escritorio para programación.', 1),
('COMP-012', 'Computadora 12', 'Equipo para prácticas académicas de informática.', 1);

-- =============================================
-- INSERTAR 12 RESERVAS (Usando iddocente 1, 2, 3 y 4)
-- =============================================
INSERT INTO reservas (iddocente, idcomputo, fecha_inicio, fecha_fin, estado) VALUES
(1, 1, '2026-11-29', '2026-11-29', 1),
(1, 2, '2026-11-29', '2026-11-29', 1),
(2, 3, '2026-11-29', '2026-11-29', 1),
(2, 4, '2026-12-06', '2026-12-06', 1),
(1, 5, '2026-12-06', '2026-12-06', 1),
(2, 6, '2026-12-06', '2026-12-06', 0),
(3, 7, '2026-12-13', '2026-12-13', 1),
(3, 8, '2026-12-13', '2026-12-13', 1),
(4, 9, '2026-12-13', '2026-12-13', 0),
(4, 10, '2026-12-20', '2026-12-20', 1),
(1, 11, '2026-12-20', '2026-12-20', 1),
(2, 12, '2026-12-20', '2026-12-20', 0);

COMMIT;
