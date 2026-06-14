# Cloud-Native Load Balancing Framework

## Overview

This project implements two adaptive cloud load balancing algorithms:

* **STAMP-VM (Spatio-Temporal Adaptive Multi-resource Placement for VM-backed Storage)** for storage load balancing.
* **AMRLB (Adaptive Multi-Resource Load Balancer)** for CPU/task scheduling.

The system is designed to optimize resource utilization, workload distribution, storage allocation, and virtual machine performance in cloud environments.

## Features

* VM-aware storage balancing
* Adaptive task scheduling
* Multi-resource optimization
* Dynamic workload rebalancing
* Energy-aware resource allocation
* Kubernetes-based deployment
* Monitoring with Prometheus and Grafana

## Technologies Used

* Python
* FastAPI
* Docker
* Kubernetes (EKS)
* AWS EC2
* AWS ECR
* Prometheus
* Grafana

## Algorithms

### STAMP-VM

A storage load balancing algorithm that considers:

* Storage utilization
* CPU utilization
* Memory utilization
* VM occupancy
* Power consumption
* Request deadlines

### AMRLB

A CPU scheduling algorithm that considers:

* VM workload
* CPU requirements
* RAM requirements
* Bandwidth utilization
* Queue pressure
* VM processing speed (MIPS)

## Architecture

User Request → Load Balancer → Kubernetes (EKS) → STAMP-VM / AMRLB → Monitoring (Prometheus & Grafana)

## Future Enhancements

* Machine Learning based workload prediction
* Auto-scaling support
* Fault-tolerant storage replication
* Reinforcement learning based scheduling

## Author

Vivek Anand

